"""Artifact cleanup eligibility and deletion."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from data_concierge_app.artifacts.paths import (
    BRONZE_SINK_TYPES,
    artifact_root,
    bronze_files_matching_run_id,
    bronze_prefixes_from_definition,
    delete_path,
    find_bronze_files,
    list_orphan_bronze_json,
    path_size_bytes,
    run_artifact_dir,
)
from data_concierge_app.database.enums import NodeExecutionStatus, RunStatus
from data_concierge_app.database.models.run import Run
from data_concierge_app.schemas.ops_artifacts import ArtifactTier
from data_concierge_app.settings import Settings
from data_concierge_app.signal_store import catalog
from data_concierge_app.signal_store.connection import get_signal_store_session
from data_concierge_app.signal_store.ddl import validate_table_name

logger = logging.getLogger(__name__)

SIGNAL_UPSERT_TYPE = "sink.signal_upsert"


@dataclass
class PurgeItem:
    run_id: str | None = None
    pipeline_name: str | None = None
    tier: ArtifactTier | None = None
    bytes: int = 0
    paths: list[str] = field(default_factory=list)
    action: str = "skipped"
    skipped_reason: str | None = None


@dataclass
class PurgeReport:
    dry_run: bool
    runs_eligible: int = 0
    runs_deleted: int = 0
    orphans_deleted: int = 0
    bytes_freed: int = 0
    items: list[PurgeItem] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RetentionConfig:
    signal_days: int
    failed_days: int
    bronze_only_days: int
    orphan_days: int


def retention_from_settings(settings: Settings, request_overrides: dict[str, int | None] | None = None) -> RetentionConfig:
    overrides = request_overrides or {}
    return RetentionConfig(
        signal_days=overrides.get("signal_retention_days") or settings.ARTIFACT_SIGNAL_RETENTION_DAYS,
        failed_days=overrides.get("failed_retention_days") or settings.ARTIFACT_FAILED_RUN_RETENTION_DAYS,
        bronze_only_days=overrides.get("bronze_only_retention_days") or settings.ARTIFACT_BRONZE_ONLY_RETENTION_DAYS,
        orphan_days=overrides.get("orphan_days") or settings.ARTIFACT_ORPHAN_BRONZE_DAYS,
    )


def _pipeline_has_signal_upsert(definition: dict) -> bool:
    for node in definition.get("nodes") or []:
        if isinstance(node, dict) and node.get("type") == SIGNAL_UPSERT_TYPE:
            return True
    return False


def _pipeline_has_bronze_sink(definition: dict) -> bool:
    for node in definition.get("nodes") or []:
        if isinstance(node, dict) and node.get("type") in BRONZE_SINK_TYPES:
            return True
    return False


def _signal_upsert_node_ids(definition: dict) -> list[str]:
    ids: list[str] = []
    for node in definition.get("nodes") or []:
        if isinstance(node, dict) and node.get("type") == SIGNAL_UPSERT_TYPE:
            node_id = node.get("id")
            if isinstance(node_id, str):
                ids.append(node_id)
    return ids


def _signal_entity_slugs(definition: dict) -> list[str]:
    slugs: list[str] = []
    for node in definition.get("nodes") or []:
        if not isinstance(node, dict) or node.get("type") != SIGNAL_UPSERT_TYPE:
            continue
        params = node.get("params") or {}
        slug = params.get("signal_entity")
        if isinstance(slug, str) and slug.strip():
            slugs.append(slug.strip())
    return slugs


def _signal_sink_executions_ok(run: Run, definition: dict) -> tuple[bool, str | None]:
    sink_ids = _signal_upsert_node_ids(definition)
    if not sink_ids:
        return True, None
    ne_by_id = {ne.node_id: ne for ne in run.node_executions}
    for node_id in sink_ids:
        ne = ne_by_id.get(node_id)
        if ne is None:
            return False, f"missing node execution for {node_id}"
        if ne.status != NodeExecutionStatus.SUCCESS.value:
            return False, f"signal sink {node_id} status is {ne.status}"
    return True, None


def _has_signal_rows(db: Session, run_id: str, definition: dict) -> bool:
    slugs = _signal_entity_slugs(definition)
    if not slugs:
        return True
    try:
        with get_signal_store_session() as signal_db:
            for slug in slugs:
                entity = catalog.get_entity_by_slug(db, slug, active_only=True)
                if entity is None:
                    continue
                table_name = validate_table_name(entity.table_name)
                row = (
                    signal_db.execute(
                        text(f"SELECT COUNT(*) AS c FROM {table_name} WHERE source_run_id = :run_id"),
                        {"run_id": run_id},
                    )
                    .mappings()
                    .first()
                )
                if row and int(row["c"]) > 0:
                    return True
    except Exception as exc:
        logger.warning("Signal store check failed for run %s: %s", run_id, exc)
        return True
    return False


def _classify_run_tier(
    run: Run,
    definition: dict,
    retention: RetentionConfig,
    tiers: set[ArtifactTier],
    now: datetime,
) -> tuple[ArtifactTier | None, str | None]:
    if run.status in (RunStatus.PENDING.value, RunStatus.RUNNING.value):
        return None, "run still active"

    finished_at = run.finished_at or run.created_at
    if finished_at.tzinfo is None:
        finished_at = finished_at.replace(tzinfo=UTC)

    has_signal = _pipeline_has_signal_upsert(definition)
    has_bronze = _pipeline_has_bronze_sink(definition)

    if has_signal and run.status == RunStatus.SUCCESS.value and "signal" in tiers:
        cutoff = now - timedelta(days=retention.signal_days)
        if finished_at >= cutoff:
            return None, f"within signal retention ({retention.signal_days}d)"
        ok, reason = _signal_sink_executions_ok(run, definition)
        if not ok:
            return None, reason
        return "signal", None

    if run.status in (RunStatus.FAILED.value, RunStatus.CANCELLED.value) and "failed" in tiers:
        cutoff = now - timedelta(days=retention.failed_days)
        if finished_at >= cutoff:
            return None, f"within failed retention ({retention.failed_days}d)"
        return "failed", None

    if has_bronze and not has_signal and run.status == RunStatus.SUCCESS.value and "bronze_only" in tiers:
        cutoff = now - timedelta(days=retention.bronze_only_days)
        if finished_at >= cutoff:
            return None, f"within bronze-only retention ({retention.bronze_only_days}d)"
        return "bronze_only", None

    return None, "not eligible for selected tiers"


def _collect_run_paths(settings: Settings, run: Run, definition: dict) -> tuple[list[str], int]:
    root = artifact_root(settings)
    paths: list[str] = []
    total_bytes = 0

    run_dir = run_artifact_dir(root, run.pipeline_id, run.id)
    if run_dir.exists():
        size = path_size_bytes(run_dir)
        paths.append(str(run_dir))
        total_bytes += size

    prefixes = bronze_prefixes_from_definition(definition)
    bronze_paths = find_bronze_files(root, prefixes, run.id)
    if not bronze_paths:
        bronze_paths = bronze_files_matching_run_id(root, run.id)
    for bp in bronze_paths:
        paths.append(str(bp))
        total_bytes += path_size_bytes(bp)

    return paths, total_bytes


def _clear_artifact_paths(db: Session, run: Run) -> None:
    for ne in run.node_executions:
        if ne.artifact_path:
            ne.artifact_path = None


def purge_run_artifacts(
    db: Session,
    settings: Settings,
    run: Run,
    *,
    tier: ArtifactTier,
    dry_run: bool,
) -> PurgeItem:
    definition = run.pipeline.definition if run.pipeline else {}
    pipeline_name = run.pipeline.name if run.pipeline else None

    if tier == "signal":
        if not _has_signal_rows(db, run.id, definition):
            return PurgeItem(
                run_id=run.id,
                pipeline_name=pipeline_name,
                tier=tier,
                action="skipped",
                skipped_reason="no signal rows for source_run_id",
            )

    paths, total_bytes = _collect_run_paths(settings, run, definition)
    if not paths:
        return PurgeItem(
            run_id=run.id,
            pipeline_name=pipeline_name,
            tier=tier,
            action="skipped",
            skipped_reason="no artifact paths found",
        )

    item = PurgeItem(
        run_id=run.id,
        pipeline_name=pipeline_name,
        tier=tier,
        bytes=total_bytes,
        paths=paths,
        action="deleted" if not dry_run else "would_delete",
    )

    if dry_run:
        return item

    freed = 0
    for path_str in paths:
        try:
            freed += delete_path(Path(path_str))
        except OSError as exc:
            logger.warning("Failed to delete %s: %s", path_str, exc)
    item.bytes = freed
    _clear_artifact_paths(db, run)
    return item


def find_eligible_runs(
    db: Session,
    settings: Settings,
    *,
    tiers: list[ArtifactTier],
    retention: RetentionConfig,
    limit: int,
) -> list[tuple[Run, ArtifactTier]]:
    tier_set = set(tiers)
    now = datetime.now(UTC)
    eligible: list[tuple[Run, ArtifactTier]] = []

    runs = (
        db.query(Run)
        .options(joinedload(Run.pipeline), joinedload(Run.node_executions))
        .filter(Run.status.notin_([RunStatus.PENDING.value, RunStatus.RUNNING.value]))
        .order_by(Run.finished_at.asc().nullsfirst(), Run.created_at.asc())
        .limit(limit * 10)
        .all()
    )

    for run in runs:
        if len(eligible) >= limit:
            break
        if run.pipeline is None:
            continue
        definition = run.pipeline.definition or {}
        tier, _reason = _classify_run_tier(run, definition, retention, tier_set, now)
        if tier is not None:
            eligible.append((run, tier))

    return eligible


def scan_runs_for_report(
    db: Session,
    settings: Settings,
    *,
    tiers: list[ArtifactTier],
    retention: RetentionConfig,
    limit: int,
) -> PurgeReport:
    report = PurgeReport(dry_run=True)
    now = datetime.now(UTC)
    tier_set = set(tiers)

    runs = (
        db.query(Run)
        .options(joinedload(Run.pipeline), joinedload(Run.node_executions))
        .filter(Run.status.notin_([RunStatus.PENDING.value, RunStatus.RUNNING.value]))
        .order_by(Run.finished_at.asc().nullsfirst(), Run.created_at.asc())
        .limit(limit * 10)
        .all()
    )

    for run in runs:
        if report.runs_eligible >= limit and "orphan" not in tier_set:
            break
        if run.pipeline is None:
            continue
        definition = run.pipeline.definition or {}
        pipeline_name = run.pipeline.name
        tier, reason = _classify_run_tier(run, definition, retention, tier_set, now)

        if tier is None:
            if reason and reason not in ("not eligible for selected tiers",):
                paths, total_bytes = _collect_run_paths(settings, run, definition)
                if paths:
                    report.items.append(
                        PurgeItem(
                            run_id=run.id,
                            pipeline_name=pipeline_name,
                            action="skipped",
                            skipped_reason=reason,
                            bytes=total_bytes,
                            paths=paths,
                        )
                    )
            continue

        paths, total_bytes = _collect_run_paths(settings, run, definition)
        if not paths:
            continue

        if tier == "signal" and not _has_signal_rows(db, run.id, definition):
            report.items.append(
                PurgeItem(
                    run_id=run.id,
                    pipeline_name=pipeline_name,
                    tier=tier,
                    action="skipped",
                    skipped_reason="no signal rows for source_run_id",
                    bytes=total_bytes,
                    paths=paths,
                )
            )
            continue

        report.runs_eligible += 1
        report.bytes_freed += total_bytes
        report.items.append(
            PurgeItem(
                run_id=run.id,
                pipeline_name=pipeline_name,
                tier=tier,
                action="would_delete",
                bytes=total_bytes,
                paths=paths,
            )
        )
        if report.runs_eligible >= limit:
            break

    if "orphan" in tier_set:
        root = artifact_root(settings)
        known = {r.id for r in db.query(Run.id).all()}
        for path in list_orphan_bronze_json(root, known, min_age_days=retention.orphan_days):
            size = path_size_bytes(path)
            report.runs_eligible += 1
            report.bytes_freed += size
            report.items.append(
                PurgeItem(
                    tier="orphan",
                    action="would_delete",
                    bytes=size,
                    paths=[str(path)],
                )
            )

    return report
