"""Recover orphaned runs after pod restart, graceful shutdown, or kube Job loss."""

from __future__ import annotations

import asyncio
import logging
import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from data_concierge_app._vendor.kube_worker import job_is_active, job_is_complete, job_is_failed
from data_concierge_app.database.connection import get_db_session
from data_concierge_app.database.enums import NodeExecutionStatus, RunStatus, WorkerMode
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.dispatcher import _dispatch_kube_run, get_dispatcher, is_kube_worker_mode
from data_concierge_app.engine.kube_jobs import delete_job, read_job_status
from data_concierge_app.engine.worker_id import get_worker_id
from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)

_TERMINAL_WITH_JOB_CLEANUP = frozenset(
    {
        RunStatus.SUCCESS.value,
        RunStatus.FAILED.value,
        RunStatus.CANCELLED.value,
    }
)


def reset_run_for_resume(run: Run) -> None:
    for ne in run.node_executions:
        if ne.status == NodeExecutionStatus.RUNNING.value:
            ne.status = NodeExecutionStatus.PENDING.value
            ne.started_at = None
    run.finished_at = None
    run.heartbeat_at = None


# Backward-compatible alias used internally.
_reset_run_for_resume = reset_run_for_resume


def find_stale_running_runs(db: Session, worker_id: str) -> list[Run]:
    settings = get_settings()
    stale_before = datetime.now(UTC) - timedelta(seconds=settings.WORKER_STALE_AFTER_SECONDS)
    return (
        db.query(Run)
        .filter(
            Run.status == RunStatus.RUNNING.value,
            Run.worker_id == worker_id,
        )
        .filter((Run.heartbeat_at.is_(None)) | (Run.heartbeat_at < stale_before))
        .all()
    )


def prepare_worker_runs_for_resume(db: Session, worker_id: str) -> list[str]:
    """Reset in-flight runs owned by this worker so they can be resumed."""
    runs = (
        db.query(Run)
        .filter(
            Run.status == RunStatus.RUNNING.value,
            Run.worker_id == worker_id,
        )
        .all()
    )
    run_ids: list[str] = []
    for run in runs:
        reset_run_for_resume(run)
        run_ids.append(run.id)
    if run_ids:
        db.commit()
    return run_ids


def reconcile_orphaned_runs() -> list[str]:
    """Resume stale RUNNING runs for this worker (in_node mode only)."""
    settings = get_settings()
    if settings.WORKER_MODE.strip().lower() != WorkerMode.IN_NODE.value:
        return []

    worker_id = get_worker_id()
    resumed: list[str] = []

    with get_db_session() as db:
        stale_runs = find_stale_running_runs(db, worker_id)
        if not stale_runs:
            return []

        for run in stale_runs:
            logger.info("Reconciling orphaned run %s (worker=%s)", run.id, worker_id)
            reset_run_for_resume(run)
            resumed.append(run.id)
        db.commit()

    dispatcher = get_dispatcher()
    for run_id in resumed:
        threading.Thread(
            target=dispatcher.dispatch,
            args=(run_id,),
            name=f"dc-resume-{run_id[:8]}",
            daemon=True,
        ).start()

    return resumed


def _heartbeat_is_stale(run: Run) -> bool:
    settings = get_settings()
    stale_before = datetime.now(UTC) - timedelta(seconds=settings.WORKER_STALE_AFTER_SECONDS)
    heartbeat = run.heartbeat_at
    if heartbeat is None:
        return True
    if heartbeat.tzinfo is None:
        heartbeat = heartbeat.replace(tzinfo=UTC)
    return heartbeat < stale_before


def reconcile_kube_runs() -> None:
    """Reconcile RUNNING runs against their Kubernetes Jobs (kube mode only)."""
    if not is_kube_worker_mode():
        return

    now = datetime.now(UTC)

    with get_db_session() as db:
        running_runs = db.query(Run).filter(Run.status == RunStatus.RUNNING.value).all()
        terminal_with_jobs = (
            db.query(Run)
            .filter(
                Run.status.in_(list(_TERMINAL_WITH_JOB_CLEANUP)),
                Run.kube_job_name.isnot(None),
            )
            .all()
        )

        for run in terminal_with_jobs:
            logger.info("Cleaning up Job %s for terminal run %s", run.kube_job_name, run.id)
            delete_job(run.kube_job_name)
            run.kube_job_name = None

        for run in running_runs:
            job_name = run.kube_job_name
            if not job_name:
                logger.warning("Run %s is RUNNING without kube_job_name; creating Job", run.id)
                try:
                    _dispatch_kube_run(run.id)
                except Exception:
                    logger.exception("Failed to create missing Job for run %s", run.id)
                continue

            job = read_job_status(job_name)
            if job is None:
                logger.info("Job %s missing for run %s; resetting nodes and recreating", job_name, run.id)
                reset_run_for_resume(run)
                db.commit()
                try:
                    _dispatch_kube_run(run.id, recreate=True)
                except Exception:
                    logger.exception("Failed to recreate Job for run %s", run.id)
                continue

            if job_is_failed(job):
                logger.info("Job %s failed for run %s", job_name, run.id)
                run.status = RunStatus.FAILED.value
                run.finished_at = now
                run.kube_job_name = None
                continue

            if job_is_complete(job):
                logger.info("Job %s completed for run %s; marking success", job_name, run.id)
                run.status = RunStatus.SUCCESS.value
                run.finished_at = now
                run.kube_job_name = None
                continue

            if job_is_active(job) and _heartbeat_is_stale(run):
                logger.warning("Job %s active but heartbeat stale for run %s; recreating", job_name, run.id)
                reset_run_for_resume(run)
                db.commit()
                delete_job(job_name)
                run.kube_job_name = None
                db.commit()
                try:
                    _dispatch_kube_run(run.id, recreate=True)
                except Exception:
                    logger.exception("Failed to recreate wedged Job for run %s", run.id)

        db.commit()


async def run_kube_reconcile_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    interval = settings.WORKER_KUBE_RECONCILE_INTERVAL_SECONDS
    while not stop_event.is_set():
        try:
            reconcile_kube_runs()
        except Exception:
            logger.exception("Kube reconcile loop error")
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
        except TimeoutError:
            continue
