"""Canonical payload shape for signal entity ``air_arrival`` (OpenSky airport arrivals)."""

from __future__ import annotations

from typing import Any

AIR_ARRIVAL_PAYLOAD_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "AirArrivalPayload",
    "type": "object",
    "required": ["source_system", "source_id", "geo_cell", "airport_icao", "flight_date"],
    "properties": {
        "source_system": {"type": "string", "const": "opensky"},
        "source_id": {"type": "string"},
        "geo_cell": {"type": "string"},
        "airport_icao": {"type": "string"},
        "flight_date": {"type": "string", "format": "date"},
        "icao24": {"type": "string"},
        "callsign": {"type": ["string", "null"]},
        "origin_icao": {"type": ["string", "null"]},
        "arrival_icao": {"type": ["string", "null"]},
        "first_seen_utc": {"type": ["string", "null"], "format": "date-time"},
        "last_seen_utc": {"type": ["string", "null"], "format": "date-time"},
        "raw": {"type": ["object", "null"]},
        "ingested_at": {"type": "string", "format": "date-time"},
        "run_id": {"type": "string"},
    },
    "additionalProperties": False,
}

AIR_ARRIVAL_ENTITY_SLUG = "air_arrival"
AIR_ARRIVAL_KEY_HINT = "Keys: {geo_cell}:opensky:{airport_icao}:{icao24}:{firstSeen}"
