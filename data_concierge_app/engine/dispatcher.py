"""Pluggable run dispatch: in-node (in-process) or kube (Job per run)."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Protocol

from data_concierge_app.database.connection import get_db_session
from data_concierge_app.database.enums import RunStatus, WorkerMode
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.executor import ExecutionError, Executor
from data_concierge_app.engine.kube_jobs import KubeJobError, create_run_job
from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)


class RunDispatcher(Protocol):
    def dispatch(self, run_id: str) -> None:
        """Enqueue or start run execution (sync; for FastAPI BackgroundTasks)."""

    async def dispatch_async(self, run_id: str) -> None:
        """Start run execution and wait until finished (async; for scheduler)."""


class KubeDispatchError(Exception):
    pass


async def execute_run_async(run_id: str) -> None:
    """Execute a run in the current asyncio event loop."""
    with get_db_session() as db:
        run = db.query(Run).filter(Run.id == run_id).first()
        if not run:
            logger.error("Run %s not found for execution", run_id)
            return
        executor = Executor(db)
        try:
            await executor.execute_run(run)
        except ExecutionError as e:
            logger.error("Run %s execution failed: %s", run_id, e)
            run.status = RunStatus.FAILED.value
            run.finished_at = datetime.now(UTC)
            db.commit()


def execute_run_background(run_id: str) -> None:
    """Execute a run in a sync context (BackgroundTasks thread pool)."""
    asyncio.run(execute_run_async(run_id))


def _dispatch_kube_run(run_id: str, *, recreate: bool = False) -> None:
    with get_db_session() as db:
        run = db.query(Run).filter(Run.id == run_id).first()
        if not run:
            raise KubeDispatchError(f"Run {run_id} not found")
        try:
            job_name = create_run_job(run, recreate=recreate)
        except KubeJobError as exc:
            raise KubeDispatchError(str(exc)) from exc

        now = datetime.now(UTC)
        run.kube_job_name = job_name
        if run.status == RunStatus.PENDING.value:
            run.status = RunStatus.RUNNING.value
            run.started_at = run.started_at or now
        run.finished_at = None
        db.commit()
        logger.info("Dispatched run %s to Job %s", run_id, job_name)


class InNodeDispatcher:
    def dispatch(self, run_id: str) -> None:
        execute_run_background(run_id)

    async def dispatch_async(self, run_id: str) -> None:
        await execute_run_async(run_id)


class KubeDispatcher:
    def dispatch(self, run_id: str) -> None:
        _dispatch_kube_run(run_id)

    async def dispatch_async(self, run_id: str) -> None:
        await asyncio.to_thread(_dispatch_kube_run, run_id)


def dispatch_run(run_id: str, *, recreate: bool = False) -> None:
    """Dispatch a run using the configured worker mode."""
    if get_settings().WORKER_MODE.strip().lower() == WorkerMode.KUBE.value:
        _dispatch_kube_run(run_id, recreate=recreate)
        return
    get_dispatcher().dispatch(run_id)


def get_dispatcher() -> RunDispatcher:
    mode = get_settings().WORKER_MODE.strip().lower()
    if mode == WorkerMode.KUBE.value:
        return KubeDispatcher()
    if mode != WorkerMode.IN_NODE.value:
        logger.warning("Unknown WORKER_MODE %r; defaulting to in_node", mode)
    return InNodeDispatcher()


def is_kube_worker_mode() -> bool:
    return get_settings().WORKER_MODE.strip().lower() == WorkerMode.KUBE.value
