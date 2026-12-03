from __future__ import annotations

from data_concierge_app.signal_store.schemas.civic_event import (
    CIVIC_EVENT_ENTITY_SLUG,
    CIVIC_EVENT_KEY_HINT,
    CIVIC_EVENT_PAYLOAD_SCHEMA,
)


def test_civic_event_payload_schema_required_fields() -> None:
    required = set(CIVIC_EVENT_PAYLOAD_SCHEMA["required"])
    assert {"source_system", "source_id", "geo_cell"} <= required
    source_system = CIVIC_EVENT_PAYLOAD_SCHEMA["properties"]["source_system"]
    assert source_system["const"] == "civic_ics"


def test_civic_event_catalog_constants() -> None:
    assert CIVIC_EVENT_ENTITY_SLUG == "civic_event"
    assert "geo_cell" in CIVIC_EVENT_KEY_HINT
    assert "civic_ics" in CIVIC_EVENT_KEY_HINT
