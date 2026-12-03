from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from data_concierge_app.app import create_app
from data_concierge_app.database.connection import get_db
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.database.models.run_log_line import RunLogLine


def _seed_logs(db: Session) -> None:
    pipeline = Pipeline(
        id="pipe-1",
        name="test-pipeline",
        definition={"nodes": [], "edges": []},
    )
    run = Run(id="run-1", pipeline_id=pipeline.id, status="success")
    db.add(pipeline)
    db.add(run)
    for i in range(1, 4):
        db.add(
            RunLogLine(
                run_id="run-1",
                created_at=datetime(2026, 6, 13, 12, 0, i, tzinfo=UTC),
                level="INFO",
                logger="data_concierge_app.test",
                node_id="n1",
                message=f"line {i}",
            )
        )
    db.commit()


def test_get_run_logs_cursor_pagination(run_log_db: Session) -> None:
    _seed_logs(run_log_db)
    app = create_app()

    def override_db():
        yield run_log_db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    resp = client.get("/api/v1/runs/run-1/logs?after_seq=0&limit=2")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["lines"]) == 2
    assert body["has_more"] is True
    assert body["lines"][0]["message"] == "line 1"
    assert body["lines"][1]["message"] == "line 2"

    resp2 = client.get(f"/api/v1/runs/run-1/logs?after_seq={body['next_after_seq']}&limit=2")
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert len(body2["lines"]) == 1
    assert body2["has_more"] is False
    assert body2["lines"][0]["message"] == "line 3"


def test_get_run_logs_not_found(run_log_db: Session) -> None:
    app = create_app()

    def override_db():
        yield run_log_db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    resp = client.get("/api/v1/runs/missing/logs")
    assert resp.status_code == 404
