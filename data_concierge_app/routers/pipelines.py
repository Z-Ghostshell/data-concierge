"""Pipeline CRUD routes."""

from __future__ import annotations

from croniter import croniter
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from data_concierge_app.database.connection import get_db
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.engine.parser import parse_pipeline_yaml, validate_pipeline_definition
from data_concierge_app.engine.pipeline_service import create_or_update_pipeline
from data_concierge_app.pipeline_groups import (
    apply_group_filter,
    list_distinct_groups,
    normalize_groups,
    pipeline_groups_from_db,
)
from data_concierge_app.pipeline_load import load_yaml_content, preview_yaml_content
from data_concierge_app.schemas.pipeline import (
    PipelineCreateRequest,
    PipelineDetailResponse,
    PipelineLoadFileResult,
    PipelineLoadPreviewFile,
    PipelineLoadPreviewRequest,
    PipelineLoadPreviewResponse,
    PipelineLoadRequest,
    PipelineLoadResponse,
    PipelineResponse,
    PipelineUpdateRequest,
)

router = APIRouter(prefix="/api/v1/pipelines", tags=["pipelines"])


def _normalize_schedule_cron(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _validate_schedule_cron(cron: str) -> None:
    try:
        croniter(cron)
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid cron expression: {exc}") from exc


def _apply_schedule_cron(pipeline: Pipeline, cron: str | None) -> None:
    pipeline.schedule_cron = cron
    definition = dict(pipeline.definition or {})
    if cron:
        definition["schedule"] = cron
    else:
        definition.pop("schedule", None)
    pipeline.definition = definition


def _pipeline_response(p: Pipeline) -> PipelineResponse:
    return PipelineResponse(
        id=p.id,
        name=p.name,
        description=p.description,
        schedule_cron=p.schedule_cron,
        enabled=p.enabled,
        groups=pipeline_groups_from_db(p.groups),
        node_count=len(p.definition.get("nodes", [])),
        edge_count=len(p.definition.get("edges", [])),
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _pipeline_detail_response(p: Pipeline) -> PipelineDetailResponse:
    return PipelineDetailResponse(
        **_pipeline_response(p).model_dump(),
        definition=p.definition,
        context_schema=p.context_schema,
    )


@router.get("", response_model=list[PipelineResponse])
def list_pipelines(
    group: str | None = Query(default=None, description="Filter by group name or __ungrouped__"),
    enabled: bool | None = Query(default=None, description="Filter by enabled status"),
    db: Session = Depends(get_db),
) -> list[PipelineResponse]:
    query = db.query(Pipeline).order_by(Pipeline.created_at.desc())
    query = apply_group_filter(query, group)
    if enabled is not None:
        query = query.filter(Pipeline.enabled == enabled)
    return [_pipeline_response(p) for p in query.all()]


@router.get("/groups", response_model=list[str])
def list_pipeline_groups(db: Session = Depends(get_db)) -> list[str]:
    return list_distinct_groups(db)


@router.post("/load/preview", response_model=PipelineLoadPreviewResponse)
def preview_pipeline_load(
    req: PipelineLoadPreviewRequest,
    db: Session = Depends(get_db),
) -> PipelineLoadPreviewResponse:
    if not req.files:
        raise HTTPException(status_code=422, detail="At least one YAML file is required")
    previews = [PipelineLoadPreviewFile(**preview_yaml_content(db, f.path, f.content, update=req.update)) for f in req.files]
    return PipelineLoadPreviewResponse(files=previews)


@router.post("/load", response_model=PipelineLoadResponse)
def load_pipelines(req: PipelineLoadRequest, db: Session = Depends(get_db)) -> PipelineLoadResponse:
    if not req.files:
        raise HTTPException(status_code=422, detail="At least one YAML file is required")
    if not req.selected_paths:
        raise HTTPException(status_code=422, detail="At least one file must be selected")

    by_path = {f.path: f for f in req.files}
    missing = [p for p in req.selected_paths if p not in by_path]
    if missing:
        raise HTTPException(status_code=422, detail={"missing_paths": missing})

    created = updated = skipped = failed = 0
    results: list[PipelineLoadFileResult] = []

    for path in req.selected_paths:
        file = by_path[path]
        preview = preview_yaml_content(db, path, file.content, update=req.update)
        if preview["action"] == "error":
            failed += 1
            results.append(
                PipelineLoadFileResult(
                    path=path,
                    result="failed",
                    pipeline_names=preview["pipeline_names"],
                    errors=preview["errors"],
                )
            )
            continue
        if preview["action"] == "skip":
            skipped += 1
            results.append(
                PipelineLoadFileResult(
                    path=path,
                    result="skipped",
                    pipeline_names=preview["pipeline_names"],
                )
            )
            continue

        outcome = load_yaml_content(db, path, file.content, update=req.update)
        if outcome.status == "created":
            db.commit()
            created += 1
            results.append(
                PipelineLoadFileResult(
                    path=path,
                    result="created",
                    pipeline_names=preview["pipeline_names"],
                )
            )
        elif outcome.status == "updated":
            db.commit()
            updated += 1
            results.append(
                PipelineLoadFileResult(
                    path=path,
                    result="updated",
                    pipeline_names=preview["pipeline_names"],
                )
            )
        elif outcome.status == "skipped":
            skipped += 1
            results.append(
                PipelineLoadFileResult(
                    path=path,
                    result="skipped",
                    pipeline_names=preview["pipeline_names"],
                )
            )
        else:
            db.rollback()
            failed += 1
            results.append(
                PipelineLoadFileResult(
                    path=path,
                    result="failed",
                    pipeline_names=preview["pipeline_names"],
                    errors=outcome.errors or preview["errors"] or ["Load failed"],
                )
            )

    return PipelineLoadResponse(
        created=created,
        updated=updated,
        skipped=skipped,
        failed=failed,
        files=results,
    )


@router.get("/{pipeline_id}", response_model=PipelineDetailResponse)
def get_pipeline(pipeline_id: str, db: Session = Depends(get_db)) -> PipelineDetailResponse:
    pipeline = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return _pipeline_detail_response(pipeline)


@router.post("", response_model=PipelineDetailResponse, status_code=201)
def create_pipeline(req: PipelineCreateRequest, db: Session = Depends(get_db)) -> PipelineDetailResponse:
    errors = validate_pipeline_definition(req.definition)
    if errors:
        raise HTTPException(status_code=422, detail={"errors": errors})

    definition = parse_pipeline_yaml(req.definition)
    pipeline = create_or_update_pipeline(db, definition)
    db.commit()
    db.refresh(pipeline)

    return _pipeline_detail_response(pipeline)


@router.patch("/{pipeline_id}", response_model=PipelineDetailResponse)
def update_pipeline(pipeline_id: str, req: PipelineUpdateRequest, db: Session = Depends(get_db)) -> PipelineDetailResponse:
    pipeline = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    if req.enabled is not None:
        pipeline.enabled = req.enabled

    if req.groups is not None:
        pipeline.groups = normalize_groups(req.groups)

    if req.schedule_cron is not None:
        cron = _normalize_schedule_cron(req.schedule_cron)
        if cron:
            _validate_schedule_cron(cron)
        _apply_schedule_cron(pipeline, cron)

    if req.definition is not None:
        errors = validate_pipeline_definition(req.definition)
        if errors:
            raise HTTPException(status_code=422, detail={"errors": errors})
        definition = parse_pipeline_yaml(req.definition)
        pipeline_model = create_or_update_pipeline(db, definition)
        db.commit()
        db.refresh(pipeline_model)
        pipeline = pipeline_model
    else:
        db.commit()
        db.refresh(pipeline)

    return _pipeline_detail_response(pipeline)


@router.delete("/{pipeline_id}", status_code=204, response_model=None)
def delete_pipeline(pipeline_id: str, db: Session = Depends(get_db)) -> None:
    pipeline = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    db.delete(pipeline)
    db.commit()
