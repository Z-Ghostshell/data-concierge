from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from data_concierge_app.app import create_app
from data_concierge_app.database.connection import get_db
from data_concierge_app.database.enums import NodeExecutionStatus, RunStatus
from data_concierge_app.database.models.node_execution import NodeExecution
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.executor import Executor


def _seed_cancelled_run(db: Session) -> Run:
    pipeline = Pipeline(
        id="pipe-restart",
        name="restart-test",
        definition={
            "nodes": [
                {"id": "a", "type": "noop"},
                {"id": "b", "type": "noop"},
                {"id": "c", "type": "noop"},
            ],
            "edges": [
                {"from": "a", "to": "b"},
                {"from": "b", "to": "c"},
            ],
        },
        enabled=True,
    )
    run = Run(
        id="run-restart",
        pipeline_id=pipeline.id,
        status=RunStatus.CANCELLED.value,
        started_at=datetime.now(UTC),
        finished_at=datetime.now(UTC),
        cancel_from_node_id="b",
    )
    db.add(pipeline)
    db.add(run)
    for node_id, node_status in [
        ("a", NodeExecutionStatus.SUCCESS.value),
        ("b", NodeExecutionStatus.CANCELLED.value),
        ("c", NodeExecutionStatus.CANCELLED.value),
    ]:
        db.add(
            NodeExecution(
                id=f"ne-{node_id}",
                run_id=run.id,
                node_id=node_id,
                node_type="noop",
                status=node_status,
            )
        )
    db.commit()
    db.refresh(run)
    return run


def test_restart_resets_downstream_to_pending(db_session: Session) -> None:
    run = _seed_cancelled_run(db_session)
    executor = Executor(db_session)
    executor.request_restart(run, "b")
    db_session.refresh(run)

    statuses = {ne.node_id: ne.status for ne in run.node_executions}
    assert statuses["a"] == "success"
    assert statuses["b"] == "pending"
    assert statuses["c"] == "pending"
    assert run.status == RunStatus.PENDING.value
    assert run.cancel_from_node_id is None
    assert run.finished_at is None


def test_restart_api(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_cancelled_run(db_session)
    app = create_app()

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db

    from data_concierge_app.routers import runs as runs_mod

    class _NoopDispatcher:
        def dispatch(self, run_id: str) -> None:
            return None

    monkeypatch.setattr(runs_mod, "get_dispatcher", lambda: _NoopDispatcher())
    client = TestClient(app)

    resp = client.post("/api/v1/runs/run-restart/steps/b/restart")
    assert resp.status_code == 200
    body = resp.json()
    statuses = {ne["node_id"]: ne["status"] for ne in body["node_executions"]}
    assert statuses["b"] == "pending"
    assert statuses["c"] == "pending"
    assert body["status"] == "pending"


def test_restart_rejects_active_run(db_session: Session) -> None:
    pipeline = Pipeline(
        id="pipe-active",
        name="active",
        definition={"nodes": [{"id": "a", "type": "noop"}], "edges": []},
        enabled=True,
    )
    run = Run(
        id="run-active",
        pipeline_id=pipeline.id,
        status=RunStatus.RUNNING.value,
    )
    db_session.add(pipeline)
    db_session.add(run)
    db_session.add(
        NodeExecution(
            id="ne-a",
            run_id=run.id,
            node_id="a",
            node_type="noop",
            status=NodeExecutionStatus.RUNNING.value,
        )
    )
    db_session.commit()

    executor = Executor(db_session)
    with pytest.raises(Exception, match="cannot be restarted"):
        executor.request_restart(run, "a")
