"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()

    # Register all node types (crawler, sinks, etc.) before handling requests.
    from data_concierge_app.database import models as _models  # noqa: F401
    from data_concierge_app.engine.registry import get_registry

    get_registry().ensure_loaded()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        from data_concierge_app.database.connection import get_db_session
        from data_concierge_app.engine.dispatcher import is_kube_worker_mode
        from data_concierge_app.engine.reconcile import (
            prepare_worker_runs_for_resume,
            reconcile_kube_runs,
            reconcile_orphaned_runs,
            run_kube_reconcile_loop,
        )
        from data_concierge_app.engine.worker_id import get_worker_id
        from data_concierge_app.signal_store.migrate_version_column import upgrade_all_signal_tables

        if settings.AUTO_LOAD_PIPELINES:
            from pathlib import Path

            from data_concierge_app.config_sync import sync_pipelines_from_dir

            loaded = await asyncio.to_thread(
                sync_pipelines_from_dir,
                Path(settings.PIPELINES_CONFIG_DIR),
            )
            if loaded:
                logger.info("Startup auto-load: %d pipeline YAML file(s) synced", loaded)

        try:
            upgrade_all_signal_tables()
        except Exception:
            pass

        if is_kube_worker_mode():
            reconcile_kube_runs()
        else:
            reconcile_orphaned_runs()

        stop_event = asyncio.Event()
        reconcile_task: asyncio.Task | None = None
        if is_kube_worker_mode():
            reconcile_task = asyncio.create_task(run_kube_reconcile_loop(stop_event))

        yield

        stop_event.set()
        if reconcile_task is not None:
            reconcile_task.cancel()
            try:
                await reconcile_task
            except asyncio.CancelledError:
                pass

        with get_db_session() as db:
            prepare_worker_runs_for_resume(db, get_worker_id())

    app = FastAPI(title="Data Concierge API", version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from data_concierge_app.routers import node_env as node_env_router
    from data_concierge_app.routers import nodes as nodes_router
    from data_concierge_app.routers import ops_artifacts as ops_artifacts_router
    from data_concierge_app.routers import pipelines as pipelines_router
    from data_concierge_app.routers import runs as runs_router
    from data_concierge_app.routers import signals as signals_router

    app.include_router(pipelines_router.router)
    app.include_router(runs_router.router)
    app.include_router(nodes_router.router)
    app.include_router(node_env_router.router)
    app.include_router(signals_router.router)
    app.include_router(ops_artifacts_router.router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "healthy", "service": "data-concierge"}

    return app
