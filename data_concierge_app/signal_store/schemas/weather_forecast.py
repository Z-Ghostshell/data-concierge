"""Canonical payload shape for signal entity ``weather_forecast`` (Open-Meteo daily grid)."""

from __future__ import annotations

from typing import Any

WEATHER_FORECAST_PAYLOAD_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "WeatherForecastPayload",
    "type": "object",
    "required": ["source_system", "source_id", "geo_cell", "forecast_date", "as_of_date"],
    "properties": {
        "source_system": {"type": "string", "const": "openmeteo"},
        "source_id": {"type": "string", "description": "Forecast date YYYY-MM-DD"},
        "geo_cell": {"type": "string", "description": "H3 or market cell id"},
        "forecast_date": {"type": "string", "format": "date"},
        "as_of_date": {"type": "string", "format": "date"},
        "center_lat": {"type": ["number", "null"]},
        "center_lon": {"type": ["number", "null"]},
        "timezone": {"type": ["string", "null"]},
        "temp_max_c": {"type": ["number", "null"]},
        "temp_min_c": {"type": ["number", "null"]},
        "precip_mm": {"type": ["number", "null"]},
        "precip_prob_pct": {"type": ["number", "null"]},
        "weather_code": {"type": ["integer", "null"]},
        "wind_max_kmh": {"type": ["number", "null"]},
        "raw": {"type": ["object", "null"]},
        "ingested_at": {"type": "string", "format": "date-time"},
        "run_id": {"type": "string"},
    },
    "additionalProperties": False,
}

WEATHER_ENTITY_SLUG = "weather"
WEATHER_FORECAST_ENTITY_SLUG = WEATHER_ENTITY_SLUG
WEATHER_KEY_HINT = "Keys: {geo_cell}:openmeteo:{forecast_date}"
WEATHER_FORECAST_KEY_HINT = WEATHER_KEY_HINT
