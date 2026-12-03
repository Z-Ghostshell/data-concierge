from __future__ import annotations

import yaml

from data_concierge_app.config_paths import pipelines_asset_root
from data_concierge_app.signal_store.schemas.air_arrival import (
    AIR_ARRIVAL_ENTITY_SLUG,
    AIR_ARRIVAL_PAYLOAD_SCHEMA,
)

_PIPELINES = pipelines_asset_root()
_AIR_ARRIVAL_TEMPLATE = _PIPELINES / "templates" / "aviation" / "air_arrival_ingest.yaml"


def test_air_arrival_ingest_template_structure() -> None:
    data = yaml.safe_load(_AIR_ARRIVAL_TEMPLATE.read_text())

    assert data["name"] == "air_arrival_ingest"
    assert data["groups"] == ["aviation", "template"]

    node_types = {n["id"]: n["type"] for n in data["nodes"]}
    assert node_types["fetch_arrivals"] == "opensky.arrivals"
    assert node_types["normalize_arrivals"] == "transform.air_arrival_normalize"
    assert node_types["store_signal_arrivals"] == "sink.signal_upsert"

    signal = next(n for n in data["nodes"] if n["id"] == "store_signal_arrivals")
    assert signal["params"]["signal_entity"] == AIR_ARRIVAL_ENTITY_SLUG
    assert signal["params"]["key_field"] == "source_id"
    assert "{{ ctx.geo_cell }}:opensky:" in signal["params"]["key_prefix"]

    edges = {(e["from"], e["to"], e.get("output_key"), e.get("input_key")) for e in data["edges"]}
    assert ("fetch_arrivals", "normalize_arrivals", "flights", None) in edges
    assert ("normalize_arrivals", "store_signal_arrivals", "records", None) in edges


def test_air_arrival_template_registers_entity() -> None:
    data = yaml.safe_load(_AIR_ARRIVAL_TEMPLATE.read_text())
    injections = data.get("signal_entity_injections") or []
    assert len(injections) == 1
    assert injections[0]["slug"] == AIR_ARRIVAL_ENTITY_SLUG
    assert injections[0]["entity_type"] == "document"
    assert injections[0]["schema_module"] == "air_arrival"


def test_air_arrival_payload_schema_documents_required_fields() -> None:
    required = set(AIR_ARRIVAL_PAYLOAD_SCHEMA["required"])
    assert {"source_system", "source_id", "geo_cell", "airport_icao", "flight_date"} <= required
