from __future__ import annotations

from data_concierge_app.signal_store.schemas.weather_forecast import (
    WEATHER_FORECAST_ENTITY_SLUG,
    WEATHER_FORECAST_KEY_HINT,
    WEATHER_FORECAST_PAYLOAD_SCHEMA,
)


def test_weather_forecast_schema_constants() -> None:
    assert WEATHER_FORECAST_ENTITY_SLUG == "weather"
    required = set(WEATHER_FORECAST_PAYLOAD_SCHEMA["required"])
    assert {"source_system", "source_id", "geo_cell"} <= required
    assert "geo_cell" in WEATHER_FORECAST_KEY_HINT
    assert "openmeteo" in WEATHER_FORECAST_KEY_HINT
