from __future__ import annotations

from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_concierge_app.app import create_app
from data_concierge_app.database.connection import get_db
from data_concierge_app.database.models.signal_backend import SignalBackend
from data_concierge_app.signal_store import catalog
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


def test_signals_api_list_and_create(admin_env: str) -> None:
    db = _catalog_session()
    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    backends = client.get("/api/v1/signals/backends")
    assert backends.status_code == 200
    assert backends.json()[0]["id"] == "default"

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
    assert create.json()["table_name"] == "sig_sample_entity"

    with patch(
        "data_concierge_app.routers.signals.signal_repo.count_rows",
        return_value=0,
    ):
        entities = client.get("/api/v1/signals/entities")
    assert entities.status_code == 200
    assert len(entities.json()) == 1
    assert entities.json()[0]["row_count"] == 0

    with patch(
        "data_concierge_app.routers.signals.signal_repo.list_rows",
        return_value=([], 0),
    ):
        rows = client.get("/api/v1/signals/entities/sample_entity/rows")
    assert rows.status_code == 200
    assert rows.json()["total"] == 0

    with patch(
        "data_concierge_app.routers.signals.signal_repo.search_rows",
        return_value=(
            [
                {
                    "signal_key": "example_places:loc:test|city|ny",
                    "payload": {"name": "Test Sample", "input_city": "City"},
                    "updated_at": "2026-01-01T00:00:00Z",
                    "source_run_id": None,
                }
            ],
            1,
        ),
    ):
        search = client.get(
            "/api/v1/signals/entities/sample_entity/search",
            params={"q": "test", "fields": "name,input_city"},
        )
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["signal_key"].startswith("example_places:")

    bad_field = client.get(
        "/api/v1/signals/entities/sample_entity/search",
        params={"q": "test", "fields": "not_a_field"},
    )
    assert bad_field.status_code == 400

    with patch(
        "data_concierge_app.routers.signals.signal_repo.search_rows_json",
        return_value=(
            [
                {
                    "signal_key": "example_places:loc:test|city|ny",
                    "payload": {"name": "Test Sample", "input_city": "City"},
                    "updated_at": "2026-01-01T00:00:00Z",
                    "source_run_id": None,
                }
            ],
            1,
        ),
    ):
        json_search = client.get(
            "/api/v1/signals/entities/sample_entity/search",
            params={"q": "Test Sample", "scope": "json"},
        )
    assert json_search.status_code == 200
    assert json_search.json()["total"] == 1

    with patch(
        "data_concierge_app.routers.signals.signal_repo.delete_rows",
        return_value=(2, ["missing:key"]),
    ):
        row_delete = client.post(
            "/api/v1/signals/entities/sample_entity/rows/delete",
            json={"keys": ["source:1", "source:2", "missing:key"]},
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )
    assert row_delete.status_code == 200
    assert row_delete.json() == {"deleted": 2, "not_found": ["missing:key"]}

    updated_row = {
        "signal_key": "source:1",
        "payload": {"name": "Updated Sample"},
        "updated_at": "2026-01-02T00:00:00Z",
        "source_run_id": None,
    }
    with patch(
        "data_concierge_app.routers.signals.signal_repo.update_row_payload",
        return_value=updated_row,
    ):
        row_update = client.put(
            "/api/v1/signals/entities/sample_entity/rows/source:1",
            json={"payload": {"name": "Updated Sample"}},
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )
    assert row_update.status_code == 200
    assert row_update.json()["payload"] == {"name": "Updated Sample"}

    with patch(
        "data_concierge_app.routers.signals.signal_repo.update_row_payload",
        return_value=None,
    ):
        missing_update = client.put(
            "/api/v1/signals/entities/sample_entity/rows/missing:key",
            json={"payload": {"name": "Nope"}},
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )
    assert missing_update.status_code == 404

    created_row = {
        "signal_key": "source:copy",
        "payload": {"name": "Copied Sample"},
        "updated_at": "2026-01-03T00:00:00Z",
        "source_run_id": None,
    }
    with patch(
        "data_concierge_app.routers.signals.signal_repo.create_row",
        return_value=created_row,
    ):
        row_create = client.post(
            "/api/v1/signals/entities/sample_entity/rows",
            json={
                "signal_key": "source:copy",
                "payload": {"name": "Copied Sample"},
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )
    assert row_create.status_code == 201
    assert row_create.json()["signal_key"] == "source:copy"
    assert row_create.json()["payload"] == {"name": "Copied Sample"}

    with patch(
        "data_concierge_app.routers.signals.signal_repo.create_row",
        return_value=None,
    ):
        duplicate_create = client.post(
            "/api/v1/signals/entities/sample_entity/rows",
            json={
                "signal_key": "source:copy",
                "payload": {"name": "Duplicate"},
            },
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )
    assert duplicate_create.status_code == 409

    no_admin_create = client.post(
        "/api/v1/signals/entities/sample_entity/rows",
        json={
            "signal_key": "source:new",
            "payload": {"name": "No Admin"},
        },
    )
    assert no_admin_create.status_code == 401

    # Non-empty collections may be soft-deleted from the catalog (dashboard confirms slug).
    delete = client.delete(
        "/api/v1/signals/entities/sample_entity",
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )
    assert delete.status_code == 204
    assert catalog.list_entities(db) == []
