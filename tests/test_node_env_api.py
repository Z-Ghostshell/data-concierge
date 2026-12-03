from __future__ import annotations

from fastapi.testclient import TestClient

from data_concierge_app.app import create_app
from data_concierge_app.crud import node_env as node_env_crud
from data_concierge_app.database.connection import get_db


def test_node_env_crud_requires_admin(db, admin_env: str) -> None:
    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    resp = client.post("/api/v1/node-envs", json={"name": "api-test"})
    assert resp.status_code == 401

    resp = client.post(
        "/api/v1/node-envs",
        json={"name": "api-test"},
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "api-test"

    resp = client.get(f"/api/v1/node-envs/{body['id']}")
    assert resp.status_code == 200
    assert resp.json()["variables"]


def test_node_env_variables_reject_unknown_key(db, admin_env: str) -> None:
    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    profile = node_env_crud.create(db, name="vars-test")
    resp = client.put(
        f"/api/v1/node-envs/{profile.id}/variables",
        json={"updates": [{"key": "NOT_A_REAL_KEY", "value": "x"}]},
        headers={"X-Data-Concierge-Admin-Key": admin_env},
    )
    assert resp.status_code == 400
