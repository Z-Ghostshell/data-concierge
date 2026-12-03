"""Transform: normalize civic ICS events for the civic_event signal entity."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)

_SOURCE_SYSTEM = "civic_ics"


class CivicEventNormalizeNode(BaseNode):
    node_type = "transform.civic_event_normalize"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        events = inputs.get("events") or []
        if not events:
            logger.warning("No civic ICS events to normalize")
            return {"records": [], "count": 0}

        now = datetime.now(UTC).isoformat()
        records: list[dict[str, Any]] = []

        for item in events:
            if not isinstance(item, dict):
                continue
            record = _normalize_event(item, run_id=ctx.run_id, ingested_at=now)
            if record is not None:
                records.append(record)

        logger.info("Normalized %d civic event records", len(records))
        return {"records": records, "count": len(records)}


def _normalize_event(
    item: dict[str, Any],
    *,
    run_id: str,
    ingested_at: str,
) -> dict[str, Any] | None:
    title = _first_str(item, "title")
    source_id = _first_str(item, "source_id")
    geo_cell = _first_str(item, "geo_cell")
    instance_date = _first_str(item, "instance_date") or _first_str(item, "start_date")
    if not title or not source_id or not geo_cell or not instance_date:
        return None

    signal_key = f"{geo_cell}:civic_ics:{source_id}:{instance_date}"

    return {
        "source_system": _SOURCE_SYSTEM,
        "source_id": source_id,
        "geo_cell": geo_cell,
        "title": title,
        "category": _first_str(item, "category"),
        "state": _first_str(item, "state"),
        "city": _first_str(item, "city"),
        "start_date": _first_str(item, "start_date"),
        "end_date": _first_str(item, "end_date"),
        "start_date_raw": _first_str(item, "start_date_raw"),
        "when_raw": _first_str(item, "when_raw"),
        "event_status": _first_str(item, "event_status"),
        "confidence": item.get("confidence"),
        "recurrence_rule": _first_str(item, "recurrence_rule"),
        "is_recurring": bool(item.get("is_recurring")),
        "series_uid": _first_str(item, "series_uid"),
        "instance_date": instance_date,
        "feed_id": _first_str(item, "feed_id"),
        "feed_url": _first_str(item, "feed_url"),
        "lat": item.get("lat"),
        "lon": item.get("lon"),
        "venue": _first_str(item, "venue"),
        "address": item.get("address") if isinstance(item.get("address"), list) else None,
        "link": _first_str(item, "link"),
        "description": _first_str(item, "description"),
        "raw": item.get("raw") if isinstance(item.get("raw"), dict) else None,
        "ingested_at": ingested_at,
        "run_id": run_id,
        "signal_key": signal_key,
    }


def _first_str(data: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        val = data.get(key)
        if val is not None and str(val).strip():
            return str(val).strip()
    return None
