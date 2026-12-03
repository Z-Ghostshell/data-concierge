from __future__ import annotations

import yaml

from data_concierge_app.config_paths import resolve_pipeline_asset_path


def _load_pipeline(relative_path: str) -> dict:
    path = resolve_pipeline_asset_path(*relative_path.split("/"))
    return yaml.safe_load(path.read_text())


def test_rss_content_analysis_yaml_has_expected_nodes() -> None:
    data = _load_pipeline("templates/rss/rss_content_analysis.yaml")
    types = {n["type"] for n in data["nodes"]}
    assert "rss.feed_collect" in types
    assert "marketing.rss_analyze" in types


def test_rss_lead_gen_yaml_has_expected_nodes() -> None:
    data = _load_pipeline("templates/rss/rss_lead_gen.yaml")
    types = {n["type"] for n in data["nodes"]}
    assert "rss.feed_collect" in types
    assert "marketing.lead_gen_analyze" in types


def test_marketing_pipelines_context_schema_has_ui_hints() -> None:
    for relative in (
        "templates/rss/rss_lead_gen.yaml",
        "templates/rss/rss_content_analysis.yaml",
    ):
        schema = _load_pipeline(relative)["context_schema"]
        assert "sources" in schema
        assert schema["sources"].get("description")
        assert schema["sources"].get("placeholder")
        assert "ai" in schema
        assert schema["ai"].get("description")
