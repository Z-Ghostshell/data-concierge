from __future__ import annotations

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from data_concierge_app.app import create_app
from data_concierge_app.database.connection import get_db
from data_concierge_app.pipeline_load import LoadYamlResult


def _client(db: MagicMock | None = None) -> TestClient:
    app = create_app()
    session = db or MagicMock()

    def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def _sample_yaml(name: str = "demo_pipeline") -> str:
    return f"""name: {name}
description: Demo pipeline
nodes:
  - id: n1
    type: crawler.guided_extract
edges: []
"""


def test_load_preview_new_pipeline() -> None:
    client = _client()
    with patch(
        "data_concierge_app.routers.pipelines.preview_yaml_content",
        return_value={
            "path": "demo.yaml",
            "pipeline_names": ["demo_pipeline"],
            "action": "create",
            "errors": [],
        },
    ):
        resp = client.post(
            "/api/v1/pipelines/load/preview",
            json={
                "files": [{"path": "demo.yaml", "content": _sample_yaml()}],
                "update": False,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["files"][0]["action"] == "create"
    assert body["files"][0]["pipeline_names"] == ["demo_pipeline"]


def test_load_preview_requires_files() -> None:
    client = _client()
    resp = client.post(
        "/api/v1/pipelines/load/preview",
        json={"files": [], "update": False},
    )
    assert resp.status_code == 422


def test_load_creates_pipeline() -> None:
    db = MagicMock()
    client = _client(db)
    with (
        patch(
            "data_concierge_app.routers.pipelines.preview_yaml_content",
            return_value={
                "path": "created.yaml",
                "pipeline_names": ["created_via_api"],
                "action": "create",
                "errors": [],
            },
        ),
        patch(
            "data_concierge_app.routers.pipelines.load_yaml_content",
            return_value=LoadYamlResult("created", []),
        ),
    ):
        resp = client.post(
            "/api/v1/pipelines/load",
            json={
                "files": [{"path": "created.yaml", "content": _sample_yaml("created_via_api")}],
                "selected_paths": ["created.yaml"],
                "update": False,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["created"] == 1
    assert body["failed"] == 0
    db.commit.assert_called_once()


def test_load_skips_without_override() -> None:
    client = _client()
    with patch(
        "data_concierge_app.routers.pipelines.preview_yaml_content",
        return_value={
            "path": "demo.yaml",
            "pipeline_names": ["demo_pipeline"],
            "action": "skip",
            "errors": [],
        },
    ):
        resp = client.post(
            "/api/v1/pipelines/load",
            json={
                "files": [{"path": "demo.yaml", "content": _sample_yaml()}],
                "selected_paths": ["demo.yaml"],
                "update": False,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["skipped"] == 1
    assert body["created"] == 0


def test_load_preview_reports_missing_schema_module() -> None:
    client = _client()
    yaml_content = """name: sample_canonical
nodes:
  - id: n1
    type: transform.sample_canonical
edges: []
signal_entity_injections:
  - slug: sample_canonical
    display_name: Sample property canonical
    entity_type: document
    schema_module: sample_canonical
"""
    with patch(
        "data_concierge_app.signal_entity_injection.importlib.import_module",
        side_effect=ModuleNotFoundError("No module named 'data_concierge_app.signal_store.schemas.sample_canonical'"),
    ):
        resp = client.post(
            "/api/v1/pipelines/load/preview",
            json={
                "files": [{"path": "sample_canonical.yaml", "content": yaml_content}],
                "update": False,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["files"][0]["action"] == "error"
    assert any("sample_canonical" in err for err in body["files"][0]["errors"])
