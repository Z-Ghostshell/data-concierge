"""Catalog payload schemas for signal entities shipped in the public tree."""

from data_concierge_app.signal_store.schemas.civic_event import (
    CIVIC_EVENT_ENTITY_SLUG,
    CIVIC_EVENT_KEY_HINT,
    CIVIC_EVENT_PAYLOAD_SCHEMA,
)
from data_concierge_app.signal_store.schemas.weather_forecast import (
    WEATHER_ENTITY_SLUG,
    WEATHER_FORECAST_ENTITY_SLUG,
    WEATHER_FORECAST_KEY_HINT,
    WEATHER_FORECAST_PAYLOAD_SCHEMA,
    WEATHER_KEY_HINT,
)

__all__ = [
    "CIVIC_EVENT_ENTITY_SLUG",
    "CIVIC_EVENT_KEY_HINT",
    "CIVIC_EVENT_PAYLOAD_SCHEMA",
    "WEATHER_ENTITY_SLUG",
    "WEATHER_FORECAST_ENTITY_SLUG",
    "WEATHER_FORECAST_KEY_HINT",
    "WEATHER_FORECAST_PAYLOAD_SCHEMA",
    "WEATHER_KEY_HINT",
]
