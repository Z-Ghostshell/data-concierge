from __future__ import annotations

from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_concierge_app.app import create_app
from data_concierge_app.database.connection import get_db
from data_concierge_app.database.models.signal_backend import SignalBackend
from tests.catalog_tables import create_signal_catalog_tables


def _catalog_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    create_signal_catalog_tables(engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = factory()
    session.add(
        SignalBackend(
            id="default",
            kind="postgres",
            display_name="Default",
            config={},
        )
    )
    session.commit()
    return session


def _client(db: Session) -> TestClient:
    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def test_time_series_config_defaults(admin_env: str) -> None:
    db = _catalog_session()
    client = _client(db)

    with (
        patch("data_concierge_app.signal_store.service.ensure_entity_table"),
        patch("data_concierge_app.signal_store.service.upgrade_entity_table_version_column"),
    ):
        client.post(
            "/api/v1/signals/entities",
            json={
                "slug": "sample_rate",
                "display_name": "Sample rate",
                "entity_type": "document",
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    resp = client.get("/api/v1/signals/entities/sample_rate/analyzers/time-series")
    assert resp.status_code == 200
    config = resp.json()["config"]
    assert config["timestamp_path"] == "$.updated_at"
    assert config["value_path"] == "$.value"


def test_set_time_series_config_requires_admin(admin_env: str) -> None:
    db = _catalog_session()
    client = _client(db)

    with (
        patch("data_concierge_app.signal_store.service.ensure_entity_table"),
        patch("data_concierge_app.signal_store.service.upgrade_entity_table_version_column"),
    ):
        client.post(
            "/api/v1/signals/entities",
            json={
                "slug": "sample_rate",
                "display_name": "Sample rate",
                "entity_type": "document",
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    denied = client.put(
        "/api/v1/signals/entities/sample_rate/analyzers/time-series",
        json={
            "config": {
                "timestamp_path": "$.observed_at",
                "value_path": "$.rate",
            }
        },
    )
    assert denied.status_code == 401

    updated = client.put(
        "/api/v1/signals/entities/sample_rate/analyzers/time-series",
        json={
            "config": {
                "timestamp_path": "$.observed_at",
                "value_path": "$.rate",
                "value_feature": "rate",
            }
        },
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )
    assert updated.status_code == 200
    assert updated.json()["config"]["value_feature"] == "rate"


def test_time_series_points_extraction(admin_env: str) -> None:
    db = _catalog_session()
    client = _client(db)

    with (
        patch("data_concierge_app.signal_store.service.ensure_entity_table"),
        patch("data_concierge_app.signal_store.service.upgrade_entity_table_version_column"),
    ):
        client.post(
            "/api/v1/signals/entities",
            json={
                "slug": "sample_rate",
                "display_name": "Sample rate",
                "entity_type": "document",
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    client.put(
        "/api/v1/signals/entities/sample_rate/analyzers/time-series",
        json={
            "config": {
                "timestamp_path": "$.observed_at",
                "value_path": "$.rate",
            }
        },
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )

    rows = [
        {
            "signal_key": "example_places:abc:2026-06-01",
            "payload": {
                "observed_at": "2026-06-10T16:35:52+00:00",
                "rate": 425.5,
            },
            "updated_at": "2026-06-10T16:35:52+00:00",
            "source_run_id": "run-1",
        },
        {
            "signal_key": "example_places:abc:epoch",
            "payload": {
                "observed_at": 1718033752000,
                "rate": "399",
            },
            "updated_at": "2026-06-10T16:35:52+00:00",
            "source_run_id": "run-1",
        },
        {
            "signal_key": "example_places:missing",
            "payload": {"observed_at": "2026-06-10T16:35:52+00:00"},
            "updated_at": "2026-06-10T16:35:52+00:00",
            "source_run_id": None,
        },
    ]

    with patch(
        "data_concierge_app.feature_analyze.time_series_service.signal_repo.list_rows",
        return_value=(rows, 3),
    ):
        resp = client.get("/api/v1/signals/entities/sample_rate/analyzers/time-series/points")

    assert resp.status_code == 200
    body = resp.json()
    assert body["total_rows"] == 3
    assert body["mapped"] == 2
    assert body["skipped"] == 1
    assert len(body["points"]) == 2
    values = [p["value"] for p in body["points"]]
    assert values == [399.0, 425.5]
    assert body["points"][0]["timestamp_ms"] < body["points"][1]["timestamp_ms"]


def test_time_series_points_limit_up_to_5000(admin_env: str) -> None:
    db = _catalog_session()
    client = _client(db)

    with (
        patch("data_concierge_app.signal_store.service.ensure_entity_table"),
        patch("data_concierge_app.signal_store.service.upgrade_entity_table_version_column"),
    ):
        client.post(
            "/api/v1/signals/entities",
            json={
                "slug": "sample_rate",
                "display_name": "Sample rate",
                "entity_type": "document",
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    with patch(
        "data_concierge_app.feature_analyze.time_series_service.signal_repo.list_rows",
        return_value=([], 0),
    ) as list_rows:
        ok = client.get("/api/v1/signals/entities/sample_rate/analyzers/time-series/points?limit=1000")
        rejected = client.get("/api/v1/signals/entities/sample_rate/analyzers/time-series/points?limit=5001")

    assert ok.status_code == 200
    assert rejected.status_code == 422
    list_rows.assert_called_once()
    assert list_rows.call_args.kwargs["limit"] == 1000
    assert list_rows.call_args.kwargs["max_limit"] == 5000


def test_time_series_config_404() -> None:
    db = _catalog_session()
    client = _client(db)

    resp = client.get("/api/v1/signals/entities/missing/analyzers/time-series")
    assert resp.status_code == 404
