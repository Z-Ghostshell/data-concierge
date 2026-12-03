"""In-process cron scheduler for pipeline execution."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from croniter import croniter

from data_concierge_app.artifacts.purge import purge_old_artifacts
from data_concierge_app.database.connection import get_db_session
from data_concierge_app.database.enums import RunStatus
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.dispatcher import get_dispatcher
from data_concierge_app.engine.executor import Executor
from data_concierge_app.engine.reconcile import reconcile_orphaned_runs
from data_concierge_app.run_logging import purge_old_run_logs
from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)


class Scheduler:
    """Lightweight in-process scheduler that checks pipeline cron schedules."""

    def __init__(self, check_interval_seconds: int = 60):
        self.check_interval = check_interval_seconds
        self._running = False
        self._last_check: dict[str, datetime] = {}

    async def start(self) -> None:
        self._running = True
        logger.info("Scheduler started (check interval: %ds)", self.check_interval)
        reconcile_orphaned_runs()

        while self._running:
            try:
                await self._check_schedules()
            except Exception:
                logger.exception("Error during schedule check")
            await asyncio.sleep(self.check_interval)

    def stop(self) -> None:
        self._running = False
        logger.info("Scheduler stopping")

    async def _check_schedules(self) -> None:
        now = datetime.now(UTC)

        with get_db_session() as db:
            settings = get_settings()
            deleted = purge_old_run_logs(db, settings.RUN_LOG_RETENTION_DAYS)
            if deleted:
                logger.info("Purged %d run log lines older than %d days", deleted, settings.RUN_LOG_RETENTION_DAYS)

            if settings.ARTIFACT_CLEANUP_ENABLED:
                report = purge_old_artifacts(db, settings, dry_run=False, limit=50)
                if report.runs_deleted or report.orphans_deleted:
                    logger.info(
                        "Artifact cleanup: runs_deleted=%d orphans=%d bytes_freed=%d",
                        report.runs_deleted,
                        report.orphans_deleted,
                        report.bytes_freed,
                    )

        with get_db_session() as db:
            pipelines = (
                db.query(Pipeline)
                .filter(
                    Pipeline.enabled.is_(True),
                    Pipeline.schedule_cron.isnot(None),
                )
                .all()
            )

            for pipeline in pipelines:
                if not pipeline.schedule_cron:
                    continue

                try:
                    if self._is_due(pipeline.id, pipeline.schedule_cron, now):
                        active = (
                            db.query(Run)
                            .filter(
                                Run.pipeline_id == pipeline.id,
                                Run.status.in_([RunStatus.PENDING.value, RunStatus.RUNNING.value]),
                            )
                            .first()
                        )
                        if active:
                            logger.info(
                                "Skipping scheduled run for %s; run %s still active",
                                pipeline.name,
                                active.id,
                            )
                            continue

                        logger.info("Triggering scheduled run for pipeline: %s", pipeline.name)
                        executor = Executor(db)
                        run = executor.create_run(pipeline, context={})
                        db.commit()
                        dispatcher = get_dispatcher()
                        await dispatcher.dispatch_async(run.id)
                        self._last_check[pipeline.id] = now
                except Exception:
                    logger.exception("Failed to run scheduled pipeline: %s", pipeline.name)

    def _is_due(self, pipeline_id: str, cron_expr: str, now: datetime) -> bool:
        last = self._last_check.get(pipeline_id)
        if last is None:
            self._last_check[pipeline_id] = now
            return False

        cron = croniter(cron_expr, last)
        next_run = cron.get_next(datetime)
        if next_run.tzinfo is None:
            next_run = next_run.replace(tzinfo=UTC)
        return now >= next_run
