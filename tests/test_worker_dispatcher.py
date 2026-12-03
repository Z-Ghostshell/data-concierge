from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Session

from data_concierge_app.database.enums import NodeExecutionStatus, RunStatus, WorkerMode
from data_concierge_app.database.models.node_execution import NodeExecution
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.dispatcher import InNodeDispatcher, KubeDispatcher, get_dispatcher
from data_concierge_app.engine.reconcile import find_stale_running_runs, prepare_worker_runs_for_resume, reconcile_orphaned_runs
from data_concierge_app.settings import get_settings


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_get_dispatcher_defaults_to_in_node(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", "in_node")
    assert isinstance(get_dispatcher(), InNodeDispatcher)


def test_get_dispatcher_kube_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", "kube")
    assert isinstance(get_dispatcher(), KubeDispatcher)


def test_kube_dispatcher_is_selected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", "kube")
    assert isinstance(get_dispatcher(), KubeDispatcher)


def _seed_running_run(
    db: Session,
    *,
    worker_id: str,
    heartbeat_at: datetime | None,
    run_id: str = "run-1",
    pipeline: Pipeline | None = None,
) -> Run:
    if pipeline is None:
        pipeline = Pipeline(
            id="pipe-1",
            name="test-pipeline",
            definition={"nodes": [], "edges": []},
            enabled=True,
        )
        db.add(pipeline)
    run = Run(
        id=run_id,
        pipeline_id=pipeline.id,
        status=RunStatus.RUNNING.value,
        worker_id=worker_id,
        heartbeat_at=heartbeat_at,
    )
    db.add(run)
    db.add(
        NodeExecution(
            id=f"ne-{run_id}",
            run_id=run.id,
            node_id="step_a",
            node_type="noop",
            status=NodeExecutionStatus.RUNNING.value,
        )
    )
    db.commit()
    return run


def test_find_stale_running_runs(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_STALE_AFTER_SECONDS", "60")
    stale = datetime.now(UTC) - timedelta(seconds=120)
    pipeline = Pipeline(
        id="pipe-1",
        name="test-pipeline",
        definition={"nodes": [], "edges": []},
        enabled=True,
    )
    db_session.add(pipeline)
    db_session.commit()
    _seed_running_run(db_session, worker_id="worker-a", heartbeat_at=stale, pipeline=pipeline)
    _seed_running_run(
        db_session,
        worker_id="worker-b",
        heartbeat_at=datetime.now(UTC),
        run_id="run-2",
        pipeline=pipeline,
    )

    found = find_stale_running_runs(db_session, "worker-a")
    assert len(found) == 1
    assert found[0].id == "run-1"


def test_prepare_worker_runs_for_resume(db_session: Session) -> None:
    run = _seed_running_run(db_session, worker_id="worker-a", heartbeat_at=datetime.now(UTC))
    resumed = prepare_worker_runs_for_resume(db_session, "worker-a")
    assert resumed == ["run-1"]
    db_session.refresh(run)
    assert run.heartbeat_at is None
    assert run.node_executions[0].status == NodeExecutionStatus.PENDING.value


def test_reconcile_orphaned_runs_dispatches_in_background(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.IN_NODE.value)
    monkeypatch.setenv("WORKER_ID", "worker-a")
    stale = datetime.now(UTC) - timedelta(seconds=120)
    _seed_running_run(db_session, worker_id="worker-a", heartbeat_at=stale)

    with (
        patch("data_concierge_app.engine.reconcile.get_db_session") as mock_session,
        patch("data_concierge_app.engine.reconcile.get_worker_id", return_value="worker-a"),
        patch("data_concierge_app.engine.reconcile.threading.Thread") as mock_thread,
        patch("data_concierge_app.engine.reconcile.get_dispatcher") as mock_get_dispatcher,
    ):
        mock_session.return_value.__enter__.return_value = db_session
        mock_get_dispatcher.return_value.dispatch = lambda _run_id: None

        resumed = reconcile_orphaned_runs()

    assert resumed == ["run-1"]
    mock_thread.assert_called_once()
