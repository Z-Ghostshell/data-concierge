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
from data_concierge_app.engine.dag import get_cancel_node_ids, get_downstream_node_ids
from data_concierge_app.engine.executor import Executor
from data_concierge_app.schemas.pipeline import EdgeDefinition, NodeDefinition


def _linear_definition() -> tuple[list[NodeDefinition], list[EdgeDefinition]]:
    nodes = [
        NodeDefinition(id="a", type="noop"),
        NodeDefinition(id="b", type="noop"),
        NodeDefinition(id="c", type="noop"),
    ]
    edges = [
        EdgeDefinition(**{"from": "a", "to": "b"}),
        EdgeDefinition(**{"from": "b", "to": "c"}),
    ]
    return nodes, edges


def test_get_downstream_node_ids() -> None:
    nodes, edges = _linear_definition()
    assert get_downstream_node_ids(nodes, edges, "a", ["a", "b", "c"]) == {"b", "c"}
    assert get_downstream_node_ids(nodes, edges, "b", ["a", "b", "c"]) == {"c"}
    assert get_downstream_node_ids(nodes, edges, "c", ["a", "b", "c"]) == set()
    assert get_cancel_node_ids(nodes, edges, "b", ["a", "b", "c"]) == {"b", "c"}


def _seed_run(db: Session, *, status: str = RunStatus.RUNNING.value) -> Run:
    pipeline = Pipeline(
        id="pipe-1",
        name="test-pipeline",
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
        id="run-1",
        pipeline_id=pipeline.id,
        status=status,
        started_at=datetime.now(UTC),
    )
    db.add(pipeline)
    db.add(run)
    for node_id, node_status in [
        ("a", NodeExecutionStatus.SUCCESS.value),
        ("b", NodeExecutionStatus.PENDING.value),
        ("c", NodeExecutionStatus.PENDING.value),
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


def test_cancel_run_step_marks_downstream(db_session: Session) -> None:
    _seed_run(db_session)
    app = create_app()

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    resp = client.post("/api/v1/runs/run-1/steps/b/cancel")
    assert resp.status_code == 200
    body = resp.json()
    statuses = {ne["node_id"]: ne["status"] for ne in body["node_executions"]}
    assert statuses["a"] == "success"
    assert statuses["b"] == "cancelled"
    assert statuses["c"] == "cancelled"
    assert body["status"] == "cancelled"


def test_cancel_run_endpoint(db_session: Session) -> None:
    _seed_run(db_session)
    app = create_app()

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    resp = client.post("/api/v1/runs/run-1/cancel")
    assert resp.status_code == 200
    body = resp.json()
    statuses = {ne["node_id"]: ne["status"] for ne in body["node_executions"]}
    assert statuses["a"] == "success"
    assert statuses["b"] == "cancelled"
    assert statuses["c"] == "cancelled"
    assert body["status"] == "cancelled"


def test_cancel_running_node_marks_run_cancelled(db_session: Session) -> None:
    pipeline = Pipeline(
        id="pipe-2",
        name="running-cancel",
        definition={"nodes": [{"id": "train", "type": "noop"}], "edges": []},
        enabled=True,
    )
    run = Run(
        id="run-2",
        pipeline_id=pipeline.id,
        status=RunStatus.RUNNING.value,
        started_at=datetime.now(UTC),
    )
    db_session.add(pipeline)
    db_session.add(run)
    db_session.add(
        NodeExecution(
            id="ne-train",
            run_id=run.id,
            node_id="train",
            node_type="noop",
            status=NodeExecutionStatus.RUNNING.value,
            started_at=datetime.now(UTC),
        )
    )
    db_session.commit()

    executor = Executor(db_session)
    executor.request_cancel(run, "train")
    db_session.refresh(run)

    assert run.status == RunStatus.CANCELLED.value
    assert run.node_executions[0].status == NodeExecutionStatus.CANCELLED.value


def test_request_cancel_rejects_finished_node(db_session: Session) -> None:
    run = _seed_run(db_session, status=RunStatus.SUCCESS.value)
    executor = Executor(db_session)
    with pytest.raises(Exception, match="cannot be cancelled"):
        executor.request_cancel(run, "b")


def test_cancel_run_step_not_found(db_session: Session) -> None:
    app = create_app()

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    resp = client.post("/api/v1/runs/missing/steps/b/cancel")
    assert resp.status_code == 404
