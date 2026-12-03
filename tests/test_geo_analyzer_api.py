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


def test_list_analyzers() -> None:
    db = _catalog_session()
    client = _client(db)

    resp = client.get("/api/v1/signals/analyzers")
    assert resp.status_code == 200
    ids = {item["id"] for item in resp.json()}
    assert ids == {"llm_stats", "geo", "time_series"}


def test_geo_config_defaults(admin_env: str) -> None:
    db = _catalog_session()
    client = _client(db)

    with (
        patch("data_concierge_app.signal_store.service.ensure_entity_table"),
        patch("data_concierge_app.signal_store.service.upgrade_entity_table_version_column"),
    ):
        client.post(
            "/api/v1/signals/entities",
            json={
                "slug": "sample_entity",
                "display_name": "Sample property",
                "entity_type": "document",
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    resp = client.get("/api/v1/signals/entities/sample_entity/analyzers/geo")
    assert resp.status_code == 200
    config = resp.json()["config"]
    assert config["latitude_path"] == "$.latitude"
    assert config["longitude_path"] == "$.longitude"
    assert config["label_path"] == "$.name"


def test_set_geo_config_requires_admin(admin_env: str) -> None:
    db = _catalog_session()
    client = _client(db)

    with (
        patch("data_concierge_app.signal_store.service.ensure_entity_table"),
        patch("data_concierge_app.signal_store.service.upgrade_entity_table_version_column"),
    ):
        client.post(
            "/api/v1/signals/entities",
            json={
                "slug": "sample_entity",
                "display_name": "Sample property",
                "entity_type": "document",
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    denied = client.put(
        "/api/v1/signals/entities/sample_entity/analyzers/geo",
        json={
            "config": {
                "latitude_path": "$.latitude",
                "longitude_path": "$.longitude",
                "label_path": "$.name",
            }
        },
    )
    assert denied.status_code == 401

    updated = client.put(
        "/api/v1/signals/entities/sample_entity/analyzers/geo",
        json={
            "config": {
                "latitude_path": "$.latitude",
                "longitude_path": "$.longitude",
                "label_path": "$.name",
                "latitude_feature": "latitude",
            }
        },
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )
    assert updated.status_code == 200
    assert updated.json()["config"]["latitude_feature"] == "latitude"


def test_geo_points_extraction(admin_env: str) -> None:
    db = _catalog_session()
    client = _client(db)

    with (
        patch("data_concierge_app.signal_store.service.ensure_entity_table"),
        patch("data_concierge_app.signal_store.service.upgrade_entity_table_version_column"),
    ):
        client.post(
            "/api/v1/signals/entities",
            json={
                "slug": "sample_entity",
                "display_name": "Sample property",
                "entity_type": "document",
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )

    rows = [
        {
            "signal_key": "example_places:abc",
            "payload": {
                "name": "Canyon Ranch Tucson",
                "latitude": 32.2872136,
                "longitude": -110.8098864,
            },
            "updated_at": "2026-06-10T16:35:52+00:00",
            "source_run_id": "run-1",
        },
        {
            "signal_key": "example_places:missing",
            "payload": {"name": "No coords"},
            "updated_at": "2026-06-10T16:35:52+00:00",
            "source_run_id": None,
        },
    ]

    with patch(
        "data_concierge_app.feature_analyze.geo_service.signal_repo.list_rows",
        return_value=(rows, 2),
    ):
        resp = client.get("/api/v1/signals/entities/sample_entity/analyzers/geo/points")

    assert resp.status_code == 200
    body = resp.json()
    assert body["total_rows"] == 2
    assert body["mapped"] == 1
    assert body["skipped"] == 1
    assert len(body["points"]) == 1
    assert body["points"][0]["label"] == "Canyon Ranch Tucson"
    assert body["points"][0]["lat"] == 32.2872136


def test_geo_config_404() -> None:
    db = _catalog_session()
    client = _client(db)

    resp = client.get("/api/v1/signals/entities/missing/analyzers/geo")
    assert resp.status_code == 404
