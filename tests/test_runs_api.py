from __future__ import annotations

import os
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from data_concierge_app.app import create_app
from data_concierge_app.database.connection import get_db
from data_concierge_app.database.models.pipeline import Pipeline

_NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _client(db: MagicMock) -> TestClient:
    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="needs Postgres")
def test_trigger_run_accepts_pipeline_name() -> None:
    db = MagicMock()
    pipeline = MagicMock(spec=Pipeline)
    pipeline.id = "uuid-123"
    pipeline.name = "sample_batch_ingest"

    query = MagicMock()
    db.query.return_value = query
    query.filter.return_value = query
    query.first.side_effect = [None, pipeline]

    client = _client(db)
    with (
        patch("data_concierge_app.routers.runs.get_pipeline_by_id_or_name", return_value=pipeline),
        patch("data_concierge_app.routers.runs.Executor") as mock_executor_cls,
    ):
        mock_executor = MagicMock()
        mock_executor_cls.return_value = mock_executor
        mock_run = MagicMock()
        mock_run.id = "run-1"
        mock_run.pipeline_id = pipeline.id
        mock_run.status = "pending"
        mock_run.context = {}
        mock_run.node_env = None
        mock_run.target_node_id = None
        mock_run.started_at = None
        mock_run.finished_at = None
        mock_run.created_at = _NOW
        mock_executor.create_run.return_value = mock_run

        resp = client.post(
            "/api/v1/pipelines/sample_batch_ingest/runs",
            json={"context": {"targets": []}},
        )

    assert resp.status_code == 201
    mock_executor.create_run.assert_called_once_with(pipeline, {"targets": []}, None, None)
