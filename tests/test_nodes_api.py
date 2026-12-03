from __future__ import annotations

from fastapi.testclient import TestClient

from data_concierge_app.app import create_app


def test_list_node_types_includes_docstrings() -> None:
    client = TestClient(create_app())
    resp = client.get("/api/v1/nodes")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) >= 1

    guided = next((n for n in body if n["type"] == "crawler.guided_extract"), None)
    assert guided is not None
    assert guided["class"] == "GuidedExtractNode"
    assert "guided" in guided["doc"].lower() or "crawl" in guided["doc"].lower()
    assert guided["module"].endswith("guided_extract")
