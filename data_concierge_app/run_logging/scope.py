"""Install and tear down per-run logging handlers."""

from __future__ import annotations

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, contextmanager

from data_concierge_app.run_logging.context import node_id_var, run_id_var
from data_concierge_app.run_logging.handler import RunLogHandler
from data_concierge_app.settings import get_settings

_DC_LOGGER_NAME = "data_concierge_app"


def _periodic_flush(handler: RunLogHandler, interval: float, stop_event: threading.Event) -> None:
    """Flush buffered run logs to Postgres on an OS thread.

    A node whose ``execute`` does blocking synchronous work starves the event
    loop, so an asyncio flush task would never run and logs would be invisible
    until the node returned. A thread keeps logs flowing regardless.
    """
    while not stop_event.wait(interval):
        handler.flush_to_db()


@asynccontextmanager
async def run_log_scope(run_id: str) -> AsyncIterator[RunLogHandler]:
    """Attach a run log handler for the duration of pipeline execution."""
    settings = get_settings()
    min_level = getattr(logging, settings.RUN_LOG_MIN_LEVEL.upper(), logging.INFO)
    handler = RunLogHandler(run_id)
    handler.setLevel(min_level)
    handler.setFormatter(logging.Formatter("%(message)s"))
    dc_logger = logging.getLogger(_DC_LOGGER_NAME)
    previous_level = dc_logger.level
    dc_logger.setLevel(min_level)
    dc_logger.addHandler(handler)

    run_token = run_id_var.set(run_id)
    stop_flush = threading.Event()
    flush_thread = threading.Thread(
        target=_periodic_flush,
        args=(handler, settings.RUN_LOG_FLUSH_INTERVAL_SECONDS, stop_flush),
        name=f"dc-runlog-{run_id[:8]}",
        daemon=True,
    )
    flush_thread.start()
    try:
        yield handler
    finally:
        stop_flush.set()
        flush_thread.join(timeout=2.0)
        handler.flush_to_db()
        dc_logger.removeHandler(handler)
        dc_logger.setLevel(previous_level)
        run_id_var.reset(run_token)


@contextmanager
def node_log_scope(node_id: str):
    """Set node attribution for log lines emitted during node execution."""
    token = node_id_var.set(node_id)
    try:
        yield
    finally:
        node_id_var.reset(token)
