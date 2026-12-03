"""Data-concierge adapter over the shared kube-worker state store.

Run status, cancel, and heartbeat stay in Postgres. This side channel is used
only for fine-grained live progress (counters / phase) that today lives in run
logs, so the UI can show "120/400" while a node is running. No-op when no Redis
URL is configured.
"""

from __future__ import annotations

from data_concierge_app._vendor.kube_worker import ProgressReporter, ProgressSnapshot, create_worker_store
from data_concierge_app.settings import get_settings

_store: ProgressReporter | None = None


def get_worker_store() -> ProgressReporter:
    global _store
    if _store is None:
        settings = get_settings()
        _store = create_worker_store(
            url=settings.WORKER_STATE_REDIS_URL or None,
            prefix=settings.WORKER_STATE_REDIS_PREFIX,
        )
    return _store


def progress_work_id(run_id: str, node_id: str) -> str:
    """Per-node progress key so parallel nodes in a run do not overwrite each other."""
    return f"{run_id}:{node_id}"


def get_node_progress(run_id: str, node_id: str) -> ProgressSnapshot | None:
    store = get_worker_store()
    if not store.enabled:
        return None
    return store.get(progress_work_id(run_id, node_id))


def clear_node_progress(run_id: str, node_id: str) -> None:
    store = get_worker_store()
    if store.enabled:
        store.clear(progress_work_id(run_id, node_id))
