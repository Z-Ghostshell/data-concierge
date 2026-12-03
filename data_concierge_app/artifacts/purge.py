"""Public entrypoint for artifact retention cleanup."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from data_concierge_app.artifacts.cleanup import (
    PurgeItem,
    PurgeReport,
    find_eligible_runs,
    purge_run_artifacts,
    retention_from_settings,
    scan_runs_for_report,
)
from data_concierge_app.artifacts.paths import (
    artifact_root,
    delete_path,
    disk_summary,
    list_orphan_bronze_json,
    top_level_usage,
)
from data_concierge_app.database.models.run import Run
from data_concierge_app.schemas.ops_artifacts import (
    ArtifactPathUsage,
    ArtifactPurgeRequest,
    ArtifactSummaryResponse,
    ArtifactTier,
    PurgeItemResponse,
    PurgeReportResponse,
)
from data_concierge_app.settings import Settings

logger = logging.getLogger(__name__)


def build_summary(settings: Settings) -> ArtifactSummaryResponse:
    root = artifact_root(settings)
    disk = disk_summary(root)
    top = [ArtifactPathUsage(name=name, bytes=size) for name, size in top_level_usage(root)]
    return ArtifactSummaryResponse(
        artifact_root=str(root),
        storage=settings.ARTIFACT_STORAGE,
        total_bytes=disk.get("total_bytes"),
        used_bytes=disk.get("used_bytes"),
        free_bytes=disk.get("free_bytes"),
        top_level=top,
        defaults={
            "cleanup_enabled": settings.ARTIFACT_CLEANUP_ENABLED,
            "signal_retention_days": settings.ARTIFACT_SIGNAL_RETENTION_DAYS,
            "failed_retention_days": settings.ARTIFACT_FAILED_RUN_RETENTION_DAYS,
            "bronze_only_retention_days": settings.ARTIFACT_BRONZE_ONLY_RETENTION_DAYS,
            "orphan_days": settings.ARTIFACT_ORPHAN_BRONZE_DAYS,
        },
    )


def _report_to_response(report: PurgeReport) -> PurgeReportResponse:
    return PurgeReportResponse(
        dry_run=report.dry_run,
        runs_eligible=report.runs_eligible,
        runs_deleted=report.runs_deleted,
        orphans_deleted=report.orphans_deleted,
        bytes_freed=report.bytes_freed,
        items=[
            PurgeItemResponse(
                run_id=item.run_id,
                pipeline_name=item.pipeline_name,
                tier=item.tier,
                bytes=item.bytes,
                paths=item.paths,
                action=item.action,
                skipped_reason=item.skipped_reason,
            )
            for item in report.items
        ],
        errors=report.errors,
    )


def purge_old_artifacts(
    db: Session,
    settings: Settings,
    *,
    dry_run: bool = False,
    limit: int = 50,
    tiers: list[ArtifactTier] | None = None,
    retention_overrides: dict[str, int | None] | None = None,
) -> PurgeReport:
    tier_list: list[ArtifactTier] = list(tiers or ["signal", "failed"])
    retention = retention_from_settings(settings, retention_overrides)

    if dry_run:
        return scan_runs_for_report(
            db,
            settings,
            tiers=tier_list,
            retention=retention,
            limit=limit,
        )

    report = PurgeReport(dry_run=False)
    eligible = find_eligible_runs(db, settings, tiers=tier_list, retention=retention, limit=limit)

    for run, tier in eligible:
        report.runs_eligible += 1
        try:
            item = purge_run_artifacts(db, settings, run, tier=tier, dry_run=False)
        except Exception as exc:
            logger.exception("Failed to purge run %s", run.id)
            report.errors.append(f"{run.id}: {exc}")
            continue

        report.items.append(item)
        if item.action == "deleted":
            report.runs_deleted += 1
            report.bytes_freed += item.bytes
        elif item.skipped_reason:
            report.errors.append(f"{run.id}: {item.skipped_reason}")

    if "orphan" in tier_list:
        root = artifact_root(settings)
        known_ids = {row[0] for row in db.query(Run.id).all()}
        orphans = list_orphan_bronze_json(root, known_ids, min_age_days=retention.orphan_days)
        remaining = max(0, limit - report.runs_deleted)
        for path in orphans[:remaining]:
            try:
                freed = delete_path(path)
                report.orphans_deleted += 1
                report.bytes_freed += freed
                report.runs_eligible += 1
                report.items.append(PurgeItem(tier="orphan", action="deleted", bytes=freed, paths=[str(path)]))
            except OSError as exc:
                report.errors.append(f"{path}: {exc}")

    db.commit()
    if report.runs_deleted or report.orphans_deleted:
        logger.info(
            "Artifact purge: runs_deleted=%d orphans_deleted=%d bytes_freed=%d",
            report.runs_deleted,
            report.orphans_deleted,
            report.bytes_freed,
        )
    return report


def execute_purge_request(db: Session, settings: Settings, body: ArtifactPurgeRequest) -> PurgeReportResponse:
    overrides = {
        "signal_retention_days": body.signal_retention_days,
        "failed_retention_days": body.failed_retention_days,
        "bronze_only_retention_days": body.bronze_only_retention_days,
        "orphan_days": body.orphan_days,
    }
    report = purge_old_artifacts(
        db,
        settings,
        dry_run=not body.confirm,
        limit=body.limit,
        tiers=list(body.tiers),
        retention_overrides=overrides,
    )
    return _report_to_response(report)
