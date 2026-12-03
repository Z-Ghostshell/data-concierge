from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_concierge_app.app import create_app
from data_concierge_app.database.connection import get_db
from data_concierge_app.database.enums import RunStatus
from data_concierge_app.database.models.node_execution import NodeExecution
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.settings import get_settings


def _db_with_run() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Pipeline.__table__.create(engine, checkfirst=True)
    Run.__table__.create(engine, checkfirst=True)
    NodeExecution.__table__.create(engine, checkfirst=True)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = factory()

    definition = {
        "name": "sample_rate_ingest",
        "nodes": [
            {
                "id": "store_rates",
                "type": "sink.signal_upsert",
                "params": {"signal_entity": "sample_rate"},
            },
            {
                "id": "store_bronze",
                "type": "sink.gcs_write",
                "params": {"prefix": "bronze/serpapi/sample_rate/batch"},
            },
        ],
        "edges": [],
    }
    pipeline = Pipeline(id="pipe-api-1", name="sample_rate_ingest", definition=definition)
    run = Run(
        id="11111111-2222-3333-4444-555555555555",
        pipeline_id=pipeline.id,
        status=RunStatus.SUCCESS.value,
        finished_at=datetime.now(UTC) - timedelta(days=10),
    )
    session.add(pipeline)
    session.add(run)
    session.add(
        NodeExecution(
            id="ne-api-1",
            run_id=run.id,
            node_id="store_rates",
            node_type="sink.signal_upsert",
            status="success",
        )
    )
    session.commit()
    return session


def test_ops_artifacts_summary_requires_admin(admin_env: str) -> None:
    app = create_app()
    client = TestClient(app)

    denied = client.get("/api/v1/ops/artifacts/summary")
    assert denied.status_code == 401

    ok = client.get(
        "/api/v1/ops/artifacts/summary",
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert "artifact_root" in body
    assert "defaults" in body


def test_ops_artifacts_preview_dry_run(admin_env: str, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(root))
    get_settings.cache_clear()

    db = _db_with_run()
    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    run_dir = root / "pipe-api-1" / "11111111-2222-3333-4444-555555555555"
    run_dir.mkdir(parents=True)
    (run_dir / "ingest.json").write_text("{}")

    with patch("data_concierge_app.artifacts.cleanup._has_signal_rows", return_value=True):
        resp = client.post(
            "/api/v1/ops/artifacts/preview",
            json={"tiers": ["signal"], "limit": 10},
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["dry_run"] is True
    assert data["runs_eligible"] == 1
    assert run_dir.exists()

    get_settings.cache_clear()


def test_ops_artifacts_purge_deletes(admin_env: str, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(root))
    get_settings.cache_clear()

    db = _db_with_run()
    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    run_dir = root / "pipe-api-1" / "11111111-2222-3333-4444-555555555555"
    run_dir.mkdir(parents=True)
    (run_dir / "ingest.json").write_text('{"x": 1}')

    with patch("data_concierge_app.artifacts.cleanup._has_signal_rows", return_value=True):
        resp = client.post(
            "/api/v1/ops/artifacts/purge",
            json={"tiers": ["signal"], "limit": 10, "confirm": True},
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["dry_run"] is False
    assert data["runs_deleted"] == 1
    assert not run_dir.exists()

    get_settings.cache_clear()
