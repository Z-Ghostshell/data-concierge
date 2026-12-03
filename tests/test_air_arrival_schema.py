from __future__ import annotations

from data_concierge_app.signal_store.schemas.air_arrival import (
    AIR_ARRIVAL_ENTITY_SLUG,
    AIR_ARRIVAL_KEY_HINT,
    AIR_ARRIVAL_PAYLOAD_SCHEMA,
)


def test_air_arrival_schema_constants() -> None:
    assert AIR_ARRIVAL_ENTITY_SLUG == "air_arrival"
    required = set(AIR_ARRIVAL_PAYLOAD_SCHEMA["required"])
    assert {"source_system", "source_id", "geo_cell", "airport_icao", "flight_date"} <= required
    assert "geo_cell" in AIR_ARRIVAL_KEY_HINT
    assert "opensky" in AIR_ARRIVAL_KEY_HINT
