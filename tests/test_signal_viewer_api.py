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


def test_list_viewers() -> None:
    db = _catalog_session()
    client = _client(db)

    resp = client.get("/api/v1/signals/viewers")
    assert resp.status_code == 200
    ids = {item["id"] for item in resp.json()}
    assert ids == {
        "single_list_table",
        "generic_json",
    }


def test_get_entity_and_viewer_config(admin_env: str) -> None:
    db = _catalog_session()
    client = _client(db)

    with (
        patch("data_concierge_app.signal_store.service.ensure_entity_table"),
        patch("data_concierge_app.signal_store.service.upgrade_entity_table_version_column"),
    ):
        create = client.post(
            "/api/v1/signals/entities",
            json={
                "slug": "sample_entity",
                "display_name": "Sample property",
                "entity_type": "document",
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )
    assert create.status_code == 201

    with patch(
        "data_concierge_app.routers.signals.signal_repo.count_rows",
        return_value=0,
    ):
        entity = client.get("/api/v1/signals/entities/sample_entity")
    assert entity.status_code == 200
    assert entity.json()["slug"] == "sample_entity"
    assert entity.json()["viewer_inspector_id"] is None

    viewer = client.get("/api/v1/signals/entities/sample_entity/viewer")
    assert viewer.status_code == 200
    body = viewer.json()
    assert body["inspector_id"] == "generic_json"
    assert len(body["available_inspectors"]) == 2


def test_set_viewer_config_requires_admin(admin_env: str) -> None:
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
        "/api/v1/signals/entities/sample_entity/viewer",
        json={"inspector_id": "generic_json"},
    )
    assert denied.status_code == 401

    updated = client.put(
        "/api/v1/signals/entities/sample_entity/viewer",
        json={"inspector_id": "generic_json"},
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )
    assert updated.status_code == 200
    assert updated.json()["inspector_id"] == "generic_json"

    with patch(
        "data_concierge_app.routers.signals.signal_repo.count_rows",
        return_value=0,
    ):
        entity = client.get("/api/v1/signals/entities/sample_entity")
    assert entity.json()["viewer_inspector_id"] == "generic_json"


def test_set_viewer_config_unknown_inspector(admin_env: str) -> None:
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

    resp = client.put(
        "/api/v1/signals/entities/sample_entity/viewer",
        json={"inspector_id": "not_real"},
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )
    assert resp.status_code == 400


def test_viewer_config_404() -> None:
    db = _catalog_session()
    client = _client(db)

    resp = client.get("/api/v1/signals/entities/missing/viewer")
    assert resp.status_code == 404
