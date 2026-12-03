from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from data_concierge_app.database.connection import get_db
from data_concierge_app.deps.admin import require_admin_key
from data_concierge_app.feature_analyze.analyzers import list_analyzer_definitions
from data_concierge_app.feature_analyze.dsl_models import FeatureExtractionPlan
from data_concierge_app.feature_analyze.geo_service import effective_geo_config, extract_geo_points
from data_concierge_app.feature_analyze.repository import (
    create_plan,
    get_latest_plan,
    get_latest_snapshot,
    list_plan_versions,
    list_snapshots,
)
from data_concierge_app.feature_analyze.service import MixedShapeError, run_analysis, sample_signal_payloads
from data_concierge_app.feature_analyze.time_series_service import (
    effective_time_series_config,
    extract_time_series_points,
)
from data_concierge_app.feature_analyze.trigger import trigger_signal_analyze
from data_concierge_app.feature_analyze.validate_samples import (
    mixed_shape_http_detail,
    validate_plan_against_samples,
)
from data_concierge_app.schemas.feature_analyze import (
    FeatureAnalyzeRequest,
    FeatureAnalyzeResponse,
    FeaturePlanResponse,
    FeaturePlanUpdateRequest,
    FeatureStackExecuteRequest,
    FeatureStackExecuteResponse,
    FeatureStackSnapshotResponse,
)
from data_concierge_app.schemas.geo_analyzer import (
    FeatureAnalyzerDefinitionResponse,
    GeoAnalyzerConfigResponse,
    GeoAnalyzerConfigUpdateRequest,
    GeoAnalyzerPointsResponse,
)
from data_concierge_app.schemas.signal import (
    SignalActiveVersionsUpdateRequest,
    SignalBackendResponse,
    SignalEntityCreateRequest,
    SignalEntityResponse,
    SignalEntityVersionResponse,
    SignalNextVersionUpdateRequest,
    SignalRowCreateRequest,
    SignalRowDeleteRequest,
    SignalRowDeleteResponse,
    SignalRowListResponse,
    SignalRowResponse,
    SignalRowUpdateRequest,
    SignalVersionAnnotationUpdateRequest,
    SignalVersionReplicateRequest,
    SignalVersionReplicateResponse,
    SignalViewerConfigResponse,
    SignalViewerConfigUpdateRequest,
    SignalViewerDefinitionResponse,
)
from data_concierge_app.schemas.time_series_analyzer import (
    TimeSeriesAnalyzerConfigResponse,
    TimeSeriesAnalyzerConfigUpdateRequest,
    TimeSeriesAnalyzerPointsResponse,
)
from data_concierge_app.signal_store import catalog, version_service
from data_concierge_app.signal_store import repository as signal_repo
from data_concierge_app.signal_store.connection import get_signal_store_session
from data_concierge_app.signal_store.repository import TIME_SERIES_LIST_ROWS_LIMIT
from data_concierge_app.signal_store.search_fields import resolve_search_fields
from data_concierge_app.signal_store.service import create_signal_entity
from data_concierge_app.signal_viewer.inspectors import (
    effective_inspector_id,
    list_inspector_definitions,
    validate_inspector_id,
)

router = APIRouter(prefix="/api/v1/signals", tags=["signals"])


def _require_active_entity(db: Session, slug: str):
    row = catalog.get_entity_by_slug(db, slug, active_only=True)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Signal entity {slug!r} not found")
    return row


def _entity_response(entity, *, row_count: int | None = None) -> SignalEntityResponse:
    data = SignalEntityResponse.model_validate(entity)
    updates: dict = {"available_versions": version_service.available_version_tags(entity)}
    if row_count is not None:
        updates["row_count"] = row_count
    return data.model_copy(update=updates)


def _version_response(v) -> SignalEntityVersionResponse:
    return SignalEntityVersionResponse(
        version=v.version,
        row_count=v.row_count,
        created_at=v.created_at,
        is_active_read=v.is_active_read,
        is_active_write=v.is_active_write,
        annotation=v.annotation,
    )


@router.get("/backends", response_model=list[SignalBackendResponse])
def list_backends(db: Session = Depends(get_db)) -> list[SignalBackendResponse]:
    return [SignalBackendResponse.model_validate(r) for r in catalog.list_backends(db)]


@router.get("/entities", response_model=list[SignalEntityResponse])
def list_entities(db: Session = Depends(get_db)) -> list[SignalEntityResponse]:
    entities = catalog.list_entities(db)
    with get_signal_store_session() as signal_db:
        return [
            _entity_response(
                e,
                row_count=signal_repo.count_rows(
                    signal_db,
                    e.table_name,
                    version=version_service.resolve_read_version(e),
                ),
            )
            for e in entities
        ]


@router.get("/viewers", response_model=list[SignalViewerDefinitionResponse])
def list_viewers() -> list[SignalViewerDefinitionResponse]:
    return [SignalViewerDefinitionResponse.model_validate(d) for d in list_inspector_definitions()]


@router.get("/analyzers", response_model=list[FeatureAnalyzerDefinitionResponse])
def list_analyzers() -> list[FeatureAnalyzerDefinitionResponse]:
    return [FeatureAnalyzerDefinitionResponse.model_validate(d) for d in list_analyzer_definitions()]


@router.get("/entities/{slug}/analyzers/geo", response_model=GeoAnalyzerConfigResponse)
def get_geo_analyzer_config(slug: str, db: Session = Depends(get_db)) -> GeoAnalyzerConfigResponse:
    entity = _require_active_entity(db, slug)
    return GeoAnalyzerConfigResponse(config=effective_geo_config(entity.geo_analyzer_config))


@router.put("/entities/{slug}/analyzers/geo", response_model=GeoAnalyzerConfigResponse)
def set_geo_analyzer_config(
    slug: str,
    body: GeoAnalyzerConfigUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> GeoAnalyzerConfigResponse:
    _require_active_entity(db, slug)
    config_dict = body.config.model_dump(mode="json")
    row = catalog.set_geo_analyzer_config(db, slug, config_dict)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Signal entity {slug!r} not found")
    db.commit()
    return GeoAnalyzerConfigResponse(config=body.config)


@router.get("/entities/{slug}/analyzers/time-series", response_model=TimeSeriesAnalyzerConfigResponse)
def get_time_series_analyzer_config(slug: str, db: Session = Depends(get_db)) -> TimeSeriesAnalyzerConfigResponse:
    entity = _require_active_entity(db, slug)
    return TimeSeriesAnalyzerConfigResponse(config=effective_time_series_config(entity.time_series_analyzer_config))


@router.put("/entities/{slug}/analyzers/time-series", response_model=TimeSeriesAnalyzerConfigResponse)
def set_time_series_analyzer_config(
    slug: str,
    body: TimeSeriesAnalyzerConfigUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> TimeSeriesAnalyzerConfigResponse:
    _require_active_entity(db, slug)
    config_dict = body.config.model_dump(mode="json")
    row = catalog.set_time_series_analyzer_config(db, slug, config_dict)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Signal entity {slug!r} not found")
    db.commit()
    return TimeSeriesAnalyzerConfigResponse(config=body.config)


@router.get("/entities/{slug}/analyzers/time-series/points", response_model=TimeSeriesAnalyzerPointsResponse)
def get_time_series_analyzer_points(
    slug: str,
    limit: int = Query(100, ge=1, le=TIME_SERIES_LIST_ROWS_LIMIT),
    key_prefix: str | None = Query(None),
    db: Session = Depends(get_db),
) -> TimeSeriesAnalyzerPointsResponse:
    _require_active_entity(db, slug)
    try:
        points, total_rows, mapped, skipped, config = extract_time_series_points(db, slug, limit=limit, key_prefix=key_prefix)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    return TimeSeriesAnalyzerPointsResponse(
        points=points,
        total_rows=total_rows,
        mapped=mapped,
        skipped=skipped,
        config=config,
    )


@router.get("/entities/{slug}/analyzers/geo/points", response_model=GeoAnalyzerPointsResponse)
def get_geo_analyzer_points(
    slug: str,
    limit: int = Query(100, ge=1, le=500),
    key_prefix: str | None = Query(None),
    db: Session = Depends(get_db),
) -> GeoAnalyzerPointsResponse:
    _require_active_entity(db, slug)
    try:
        points, total_rows, mapped, skipped, config = extract_geo_points(db, slug, limit=limit, key_prefix=key_prefix)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    return GeoAnalyzerPointsResponse(
        points=points,
        total_rows=total_rows,
        mapped=mapped,
        skipped=skipped,
        config=config,
    )


@router.get("/entities/{slug}", response_model=SignalEntityResponse)
def get_entity(slug: str, db: Session = Depends(get_db)) -> SignalEntityResponse:
    entity = _require_active_entity(db, slug)
    with get_signal_store_session() as signal_db:
        read_version = version_service.resolve_read_version(entity)
        row_count = signal_repo.count_rows(signal_db, entity.table_name, version=read_version)
    return _entity_response(entity, row_count=row_count)


@router.get("/entities/{slug}/viewer", response_model=SignalViewerConfigResponse)
def get_viewer_config(slug: str, db: Session = Depends(get_db)) -> SignalViewerConfigResponse:
    entity = _require_active_entity(db, slug)
    return SignalViewerConfigResponse(
        inspector_id=effective_inspector_id(entity.viewer_inspector_id),
        available_inspectors=[SignalViewerDefinitionResponse.model_validate(d) for d in list_inspector_definitions()],
    )


@router.put("/entities/{slug}/viewer", response_model=SignalViewerConfigResponse)
def set_viewer_config(
    slug: str,
    body: SignalViewerConfigUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalViewerConfigResponse:
    _require_active_entity(db, slug)
    try:
        inspector_id = validate_inspector_id(body.inspector_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    row = catalog.set_viewer_inspector(db, slug, inspector_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Signal entity {slug!r} not found")
    db.commit()
    return SignalViewerConfigResponse(
        inspector_id=inspector_id,
        available_inspectors=[SignalViewerDefinitionResponse.model_validate(d) for d in list_inspector_definitions()],
    )


@router.post("/entities", response_model=SignalEntityResponse, status_code=status.HTTP_201_CREATED)
def create_entity(
    payload: SignalEntityCreateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalEntityResponse:
    try:
        row = create_signal_entity(
            db,
            slug=payload.slug,
            display_name=payload.display_name,
            entity_type=payload.entity_type,
            backend_id=payload.backend_id,
            key_hint=payload.key_hint,
            payload_schema=payload.payload_schema,
        )
    except ValueError as e:
        msg = str(e)
        code = status.HTTP_409_CONFLICT if "already exists" in msg else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg) from e
    return _entity_response(row, row_count=0)


@router.delete("/entities/{slug}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_entity(
    slug: str,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> None:
    _require_active_entity(db, slug)
    catalog.soft_delete_entity(db, slug)
    db.commit()


@router.get("/entities/{slug}/search", response_model=SignalRowListResponse)
def search_entity_rows(
    slug: str,
    q: str = Query(..., min_length=1, max_length=500),
    fields: str | None = Query(None, max_length=500),
    scope: str = Query("fields", pattern="^(fields|json)$"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    version: str | None = Query(None),
    db: Session = Depends(get_db),
) -> SignalRowListResponse:
    entity = _require_active_entity(db, slug)
    query = q.strip()
    if not query:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Search query is required")
    try:
        read_version = version_service.resolve_read_version(entity, version)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    with get_signal_store_session() as signal_db:
        if scope == "json":
            try:
                items, total = signal_repo.search_rows_json(
                    signal_db,
                    entity.table_name,
                    version=read_version,
                    q=query,
                    limit=limit,
                    offset=offset,
                )
            except ValueError as e:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
        else:
            field_list = [part.strip() for part in fields.split(",") if part.strip()] if fields else None
            try:
                search_fields = resolve_search_fields(slug, field_list)
                if len(query) < 2:
                    raise ValueError("Search query must be at least 2 characters")
                items, total = signal_repo.search_rows(
                    signal_db,
                    entity.table_name,
                    version=read_version,
                    q=query,
                    fields=search_fields,
                    limit=limit,
                    offset=offset,
                )
            except ValueError as e:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return SignalRowListResponse(
        items=[SignalRowResponse(**r) for r in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/entities/{slug}/rows", response_model=SignalRowListResponse)
def list_entity_rows(
    slug: str,
    limit: int = Query(50, ge=1, le=10_000),
    offset: int = Query(0, ge=0),
    key_prefix: str | None = Query(None),
    version: str | None = Query(None),
    db: Session = Depends(get_db),
) -> SignalRowListResponse:
    entity = _require_active_entity(db, slug)
    try:
        read_version = version_service.resolve_read_version(entity, version)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    with get_signal_store_session() as signal_db:
        items, total = signal_repo.list_rows(
            signal_db,
            entity.table_name,
            version=read_version,
            limit=limit,
            offset=offset,
            key_prefix=key_prefix,
            max_limit=10_000,
        )
    return SignalRowListResponse(
        items=[SignalRowResponse(**r) for r in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/entities/{slug}/rows/{signal_key:path}", response_model=SignalRowResponse)
def get_entity_row(
    slug: str,
    signal_key: str,
    version: str | None = Query(None),
    db: Session = Depends(get_db),
) -> SignalRowResponse:
    entity = _require_active_entity(db, slug)
    try:
        read_version = version_service.resolve_read_version(entity, version)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    with get_signal_store_session() as signal_db:
        row = signal_repo.get_row(signal_db, entity.table_name, signal_key, version=read_version)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Signal row not found")
    return SignalRowResponse(**row)


@router.put("/entities/{slug}/rows/{signal_key:path}", response_model=SignalRowResponse)
def update_entity_row(
    slug: str,
    signal_key: str,
    body: SignalRowUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalRowResponse:
    entity = _require_active_entity(db, slug)
    try:
        write_version = version_service.resolve_read_version(entity, body.version)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    with get_signal_store_session() as signal_db:
        row = signal_repo.update_row_payload(
            signal_db,
            entity.table_name,
            signal_key,
            body.payload,
            version=write_version,
        )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Signal row not found")
    return SignalRowResponse(**row)


@router.post(
    "/entities/{slug}/rows",
    response_model=SignalRowResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_entity_row(
    slug: str,
    body: SignalRowCreateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalRowResponse:
    entity = _require_active_entity(db, slug)
    try:
        write_version = version_service.resolve_read_version(entity, body.version)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    with get_signal_store_session() as signal_db:
        try:
            row = signal_repo.create_row(
                signal_db,
                entity.table_name,
                body.signal_key,
                body.payload,
                version=write_version,
            )
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Signal row already exists",
        )
    return SignalRowResponse(**row)


@router.post("/entities/{slug}/rows/delete", response_model=SignalRowDeleteResponse)
def delete_entity_rows(
    slug: str,
    body: SignalRowDeleteRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalRowDeleteResponse:
    entity = _require_active_entity(db, slug)
    keys = [key.strip() for key in body.keys if key.strip()]
    if not keys:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No keys provided")
    try:
        delete_version = version_service.resolve_read_version(entity, body.version)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    with get_signal_store_session() as signal_db:
        deleted, not_found = signal_repo.delete_rows(
            signal_db,
            entity.table_name,
            keys,
            version=delete_version,
        )
    return SignalRowDeleteResponse(deleted=deleted, not_found=not_found)


@router.get("/entities/{slug}/versions", response_model=list[SignalEntityVersionResponse])
def list_entity_versions(slug: str, db: Session = Depends(get_db)) -> list[SignalEntityVersionResponse]:
    _require_active_entity(db, slug)
    try:
        versions = version_service.list_versions_with_counts(db, slug)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    return [_version_response(v) for v in versions]


@router.post(
    "/entities/{slug}/versions",
    response_model=SignalEntityVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_entity_version(
    slug: str,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalEntityVersionResponse:
    _require_active_entity(db, slug)
    try:
        row = version_service.create_empty_version(db, slug)
        db.commit()
        db.refresh(row)
        versions = version_service.list_versions_with_counts(db, slug)
        created = next(v for v in versions if v.version == row.version)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return _version_response(created)


@router.put("/entities/{slug}/versions/{version}/annotation", response_model=SignalEntityVersionResponse)
def set_entity_version_annotation(
    slug: str,
    version: str,
    body: SignalVersionAnnotationUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalEntityVersionResponse:
    _require_active_entity(db, slug)
    try:
        row = version_service.set_version_annotation(db, slug, version, body.annotation)
        db.commit()
        versions = version_service.list_versions_with_counts(db, slug)
        updated = next(v for v in versions if v.version == row.version)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return _version_response(updated)


@router.delete("/entities/{slug}/versions/{version}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_entity_version(
    slug: str,
    version: str,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> None:
    _require_active_entity(db, slug)
    try:
        version_service.delete_version(db, slug, version)
        db.commit()
    except ValueError as e:
        msg = str(e)
        code = status.HTTP_409_CONFLICT if "cannot delete" in msg else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg) from e


@router.post("/entities/{slug}/versions/replicate", response_model=SignalVersionReplicateResponse)
def replicate_entity_version(
    slug: str,
    body: SignalVersionReplicateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalVersionReplicateResponse:
    _require_active_entity(db, slug)
    try:
        rows_copied = version_service.replicate_version(
            db,
            slug,
            source_version=body.source_version,
            target_version=body.target_version,
            confirm_non_empty_target=body.confirm_non_empty_target,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return SignalVersionReplicateResponse(rows_copied=rows_copied)


@router.put("/entities/{slug}/versions/active", response_model=SignalEntityResponse)
def set_entity_active_versions(
    slug: str,
    body: SignalActiveVersionsUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalEntityResponse:
    _require_active_entity(db, slug)
    if body.active_read_version is None and body.active_write_version is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No version fields provided")
    try:
        entity = version_service.set_active_versions(
            db,
            slug,
            active_read_version=body.active_read_version,
            active_write_version=body.active_write_version,
        )
        db.commit()
        db.refresh(entity)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    with get_signal_store_session() as signal_db:
        read_version = version_service.resolve_read_version(entity)
        row_count = signal_repo.count_rows(signal_db, entity.table_name, version=read_version)
    return _entity_response(entity, row_count=row_count)


@router.put("/entities/{slug}/versions/next", response_model=SignalEntityResponse)
def set_entity_next_version(
    slug: str,
    body: SignalNextVersionUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> SignalEntityResponse:
    _require_active_entity(db, slug)
    try:
        entity = version_service.set_next_version(db, slug, body.next_version)
        db.commit()
        db.refresh(entity)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    with get_signal_store_session() as signal_db:
        read_version = version_service.resolve_read_version(entity)
        row_count = signal_repo.count_rows(signal_db, entity.table_name, version=read_version)
    return _entity_response(entity, row_count=row_count)


def _plan_response(slug: str, plan) -> FeaturePlanResponse:
    return FeaturePlanResponse(
        id=plan.id,
        signal_entity_id=plan.signal_entity_id,
        signal_slug=slug,
        version=plan.version,
        dsl=plan.dsl,
        analyzer_type=plan.analyzer_type,
        created_by_run_id=plan.created_by_run_id,
        created_at=plan.created_at,
    )


def _snapshot_response(slug: str, snap) -> FeatureStackSnapshotResponse:
    return FeatureStackSnapshotResponse(
        id=snap.id,
        signal_entity_id=snap.signal_entity_id,
        signal_slug=slug,
        plan_id=snap.plan_id,
        plan_version=snap.plan_version,
        run_id=snap.run_id,
        sample_size=snap.sample_size,
        key_prefix=snap.key_prefix,
        statistics=snap.statistics,
        created_at=snap.created_at,
    )


@router.post(
    "/entities/{slug}/analyze",
    response_model=FeatureAnalyzeResponse,
    status_code=status.HTTP_201_CREATED,
)
def analyze_entity(
    slug: str,
    body: FeatureAnalyzeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> FeatureAnalyzeResponse:
    _require_active_entity(db, slug)
    suffix = (body.plan_prompt_suffix or "").strip() or None
    result = trigger_signal_analyze(
        db,
        slug,
        sample_size=body.sample_size,
        key_prefix=body.key_prefix,
        regenerate_plan=body.regenerate_plan,
        plan_prompt_suffix=suffix,
        background_tasks=background_tasks,
    )
    return FeatureAnalyzeResponse(**result)


@router.get("/entities/{slug}/feature-plan/latest", response_model=FeaturePlanResponse)
def get_latest_feature_plan(slug: str, db: Session = Depends(get_db)) -> FeaturePlanResponse:
    entity = _require_active_entity(db, slug)
    plan = get_latest_plan(db, entity.id)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No feature extraction plan yet")
    return _plan_response(slug, plan)


@router.get("/entities/{slug}/feature-plan/versions", response_model=list[FeaturePlanResponse])
def list_feature_plan_versions(slug: str, db: Session = Depends(get_db)) -> list[FeaturePlanResponse]:
    entity = _require_active_entity(db, slug)
    plans = list_plan_versions(db, entity.id)
    return [_plan_response(slug, p) for p in plans]


@router.put("/entities/{slug}/feature-plan", response_model=FeaturePlanResponse)
def upsert_feature_plan(
    slug: str,
    body: FeaturePlanUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> FeaturePlanResponse:
    entity = _require_active_entity(db, slug)
    try:
        plan_model = FeatureExtractionPlan.from_dsl(body.dsl)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    try:
        payloads, _ = sample_signal_payloads(db, slug, sample_size=50)
        if payloads:
            validate_plan_against_samples(payloads, plan_model)
    except MixedShapeError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=mixed_shape_http_detail(e),
        ) from e
    row = create_plan(db, signal_entity_id=entity.id, dsl=plan_model.to_dsl())
    db.commit()
    db.refresh(row)
    return _plan_response(slug, row)


@router.get("/entities/{slug}/feature-stack/latest", response_model=FeatureStackSnapshotResponse)
def get_latest_feature_stack(slug: str, db: Session = Depends(get_db)) -> FeatureStackSnapshotResponse:
    entity = _require_active_entity(db, slug)
    snap = get_latest_snapshot(db, entity.id)
    if snap is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No feature stack snapshot yet")
    return _snapshot_response(slug, snap)


@router.get("/entities/{slug}/feature-stack", response_model=list[FeatureStackSnapshotResponse])
def list_feature_stacks(slug: str, limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> list[FeatureStackSnapshotResponse]:
    entity = _require_active_entity(db, slug)
    snaps = list_snapshots(db, entity.id, limit=limit)
    return [_snapshot_response(slug, s) for s in snaps]


@router.post("/entities/{slug}/feature-stack/execute", response_model=FeatureStackExecuteResponse)
async def execute_feature_stack(
    slug: str,
    body: FeatureStackExecuteRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> FeatureStackExecuteResponse:
    _require_active_entity(db, slug)
    try:
        suffix = (body.plan_prompt_suffix or "").strip() or None
        result = await run_analysis(
            db,
            slug,
            sample_size=body.sample_size,
            key_prefix=body.key_prefix,
            regenerate_plan=body.regenerate_plan,
            dsl_override=body.dsl,
            persist_snapshot=False,
            plan_prompt_suffix=suffix,
        )
        db.commit()
    except MixedShapeError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=mixed_shape_http_detail(e),
        ) from e
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return FeatureStackExecuteResponse(**result)
