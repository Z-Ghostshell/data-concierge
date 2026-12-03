"""Tests for RecordProgress and per-node worker-state keys."""

from __future__ import annotations

import logging

import pytest

from data_concierge_app._vendor.kube_worker import RedisWorkerStore


class FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def set(self, name: str, value: str, ex: int | None = None) -> None:
        self.store[name] = value

    def get(self, name: str) -> str | None:
        return self.store.get(name)

    def exists(self, name: str) -> int:
        return 1 if name in self.store else 0

    def delete(self, *names: str) -> None:
        for name in names:
            self.store.pop(name, None)


@pytest.fixture
def redis_store(monkeypatch):
    from data_concierge_app.engine import worker_state
    from data_concierge_app.run_logging.context import node_id_var, run_id_var

    client = FakeRedis()
    store = RedisWorkerStore(url="redis://fake", prefix="data-concierge", client=client, throttle_seconds=0.0)
    monkeypatch.setattr(worker_state, "_store", store)
    run_token = run_id_var.set("run-1")
    node_token = node_id_var.set("consolidate_properties")
    try:
        yield store, client
    finally:
        run_id_var.reset(run_token)
        node_id_var.reset(node_token)


def test_progress_work_id():
    from data_concierge_app.engine.worker_state import progress_work_id

    assert progress_work_id("run-1", "step-a") == "run-1:step-a"


def test_record_progress_ticks_and_clears(redis_store, caplog):
    from data_concierge_app.engine.record_progress import RecordProgress
    from data_concierge_app.engine.worker_state import get_node_progress

    store, _client = redis_store
    caplog.set_level(logging.INFO)

    progress = RecordProgress(total=3, label="Test batch", log_every=1, unit="properties")
    progress.tick()
    progress.tick()
    snapshot = get_node_progress("run-1", "consolidate_properties")
    assert snapshot is not None
    assert snapshot.processed == 2
    assert snapshot.total == 3

    progress.finish("done")
    assert get_node_progress("run-1", "consolidate_properties") is None
    assert any("Test batch" in r.message for r in caplog.records)


def test_record_progress_logs_without_redis(monkeypatch, caplog):
    from data_concierge_app.engine import worker_state
    from data_concierge_app.engine.record_progress import RecordProgress
    from data_concierge_app.run_logging.context import node_id_var, run_id_var

    monkeypatch.setattr(worker_state, "_store", worker_state.create_worker_store(url=""))
    run_token = run_id_var.set("run-1")
    node_token = node_id_var.set("n1")
    caplog.set_level(logging.INFO)
    try:
        progress = RecordProgress(total=2, label="Local", log_every=1)
        progress.tick()
        progress.finish()
    finally:
        run_id_var.reset(run_token)
        node_id_var.reset(node_token)

    assert any("Local" in r.message for r in caplog.records)


def test_node_progress_api_view(redis_store):
    from data_concierge_app.engine.record_progress import RecordProgress
    from data_concierge_app.routers.runs import _node_progress

    progress = RecordProgress(total=18, label="Property batch", log_every=50, unit="properties")
    for _ in range(5):
        progress.tick()

    view = _node_progress("run-1", "consolidate_properties", node_status="running")
    assert view is not None
    assert view.processed == 5
    assert view.total == 18
    assert view.node_id == "consolidate_properties"

    assert _node_progress("run-1", "consolidate_properties", node_status="success") is None
