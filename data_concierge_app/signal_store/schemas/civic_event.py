"""Canonical payload shape for signal entity ``civic_event`` (ICS civic calendars)."""

from __future__ import annotations

from typing import Any

CIVIC_EVENT_PAYLOAD_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "CivicEventPayload",
    "type": "object",
    "required": ["source_system", "source_id", "geo_cell"],
    "properties": {
        "source_system": {"type": "string", "const": "civic_ics"},
        "source_id": {"type": "string"},
        "geo_cell": {"type": "string"},
        "title": {"type": ["string", "null"]},
        "category": {"type": ["string", "null"]},
        "state": {"type": ["string", "null"]},
        "city": {"type": ["string", "null"]},
        "start_date": {"type": ["string", "null"], "format": "date"},
        "end_date": {"type": ["string", "null"], "format": "date"},
        "start_date_raw": {"type": ["string", "null"]},
        "when_raw": {"type": ["string", "null"]},
        "event_status": {"type": ["string", "null"]},
        "confidence": {"type": ["number", "null"]},
        "recurrence_rule": {"type": ["string", "null"]},
        "is_recurring": {"type": ["boolean", "null"]},
        "series_uid": {"type": ["string", "null"]},
        "instance_date": {"type": ["string", "null"], "format": "date"},
        "feed_id": {"type": ["string", "null"]},
        "feed_url": {"type": ["string", "null"]},
        "lat": {"type": ["number", "null"]},
        "lon": {"type": ["number", "null"]},
        "venue": {"type": ["string", "null"]},
        "address": {"type": ["array", "null"], "items": {"type": "string"}},
        "link": {"type": ["string", "null"]},
        "description": {"type": ["string", "null"]},
        "raw": {"type": ["object", "null"]},
        "ingested_at": {"type": "string", "format": "date-time"},
        "run_id": {"type": "string"},
    },
    "additionalProperties": False,
}

CIVIC_EVENT_ENTITY_SLUG = "civic_event"
CIVIC_EVENT_KEY_HINT = "Keys: {geo_cell}:civic_ics:{source_id}:{instance_date}"
