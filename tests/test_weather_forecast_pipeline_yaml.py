from __future__ import annotations

import yaml

from data_concierge_app.config_paths import pipelines_asset_root
from data_concierge_app.signal_store.schemas.weather_forecast import (
    WEATHER_ENTITY_SLUG,
    WEATHER_FORECAST_PAYLOAD_SCHEMA,
)

_PIPELINES = pipelines_asset_root()
_WEATHER_TEMPLATE = _PIPELINES / "templates" / "weather" / "weather_forecast_ingest.yaml"


def test_weather_forecast_ingest_template_structure() -> None:
    data = yaml.safe_load(_WEATHER_TEMPLATE.read_text())

    assert data["name"] == "weather_forecast_ingest"
    assert data["groups"] == ["weather", "template"]
    assert "bounds" not in data

    node_types = {n["id"]: n["type"] for n in data["nodes"]}
    assert node_types["fetch_forecast"] == "openmeteo.forecast"
    assert node_types["normalize_forecast"] == "transform.weather_forecast_normalize"
    assert node_types["store_signal_weather"] == "sink.signal_upsert"

    signal = next(n for n in data["nodes"] if n["id"] == "store_signal_weather")
    assert signal["params"]["signal_entity"] == WEATHER_ENTITY_SLUG
    assert signal["params"]["key_field"] == "source_id"
    assert "{{ ctx.geo_cell }}:openmeteo:" in signal["params"]["key_prefix"]

    edges = {(e["from"], e["to"], e.get("output_key"), e.get("input_key")) for e in data["edges"]}
    assert ("fetch_forecast", "normalize_forecast", "daily", None) in edges
    assert ("normalize_forecast", "store_signal_weather", "records", None) in edges


def test_weather_forecast_template_registers_weather_entity() -> None:
    data = yaml.safe_load(_WEATHER_TEMPLATE.read_text())
    injections = data.get("signal_entity_injections") or []
    assert len(injections) == 1
    assert injections[0]["slug"] == WEATHER_ENTITY_SLUG
    assert injections[0]["entity_type"] == "document"
    assert injections[0]["schema_module"] == "weather_forecast"


def test_weather_forecast_payload_schema_documents_required_fields() -> None:
    required = set(WEATHER_FORECAST_PAYLOAD_SCHEMA["required"])
    assert {"source_system", "source_id", "geo_cell", "forecast_date", "as_of_date"} <= required
