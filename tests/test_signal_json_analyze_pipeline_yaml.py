from __future__ import annotations

import yaml

from data_concierge_app.config_paths import resolve_pipeline_asset_path

PIPELINE = resolve_pipeline_asset_path("templates", "signal", "signal_json_analyze.yaml")


def test_signal_json_analyze_pipeline_yaml() -> None:
    data = yaml.safe_load(PIPELINE.read_text())
    assert data["name"] == "signal_json_analyze"
    node_types = {n["id"]: n["type"] for n in data["nodes"]}
    assert node_types["sample_signals"] == "source.signal_sample"
    assert node_types["analyze_json_features"] == "analyzer.json_feature"
    assert node_types["store_feature_stack"] == "sink.feature_stack"
    assert "signal_slug" in data["context_schema"]
