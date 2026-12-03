"""Transform: normalize OpenSky airport arrivals for the air_arrival signal entity."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)

_DEFAULT_TIMEZONE = "America/New_York"


class AirArrivalNormalizeNode(BaseNode):
    node_type = "transform.air_arrival_normalize"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        geo_cell = str(self.params.get("geo_cell", "")).strip()
        if not geo_cell:
            raise ValueError("transform.air_arrival_normalize requires 'geo_cell' param")

        flights = inputs.get("flights") or []
        if not flights:
            logger.warning("No OpenSky arrivals to normalize")
            return {"records": [], "count": 0}

        timezone = _str_param(inputs.get("timezone")) or _str_param(self.params.get("timezone"))
        timezone = timezone or _DEFAULT_TIMEZONE
        now = datetime.now(UTC).isoformat()
        records: list[dict[str, Any]] = []

        for item in flights:
            if not isinstance(item, dict):
                continue
            record = _normalize_flight(item, geo_cell=geo_cell, timezone=timezone, now=now, run_id=ctx.run_id)
            if record:
                records.append(record)

        logger.info("Normalized %d air arrival records for geo_cell %s", len(records), geo_cell)
        return {"records": records, "count": len(records)}


def _normalize_flight(
    item: dict[str, Any],
    *,
    geo_cell: str,
    timezone: str,
    now: str,
    run_id: str,
) -> dict[str, Any] | None:
    airport_icao = _str_param(item.get("airport_icao"))
    icao24 = _str_param(item.get("icao24"))
    first_seen = item.get("firstSeen")
    if not airport_icao or not icao24 or first_seen is None:
        return None

    try:
        first_seen_int = int(first_seen)
    except (TypeError, ValueError):
        return None

    source_id = f"{airport_icao}:{icao24.lower()}:{first_seen_int}"
    flight_date = _str_param(item.get("flight_date")) or _date_from_unix(first_seen_int, timezone)

    return {
        "source_system": "opensky",
        "source_id": source_id,
        "geo_cell": geo_cell,
        "airport_icao": airport_icao,
        "flight_date": flight_date,
        "icao24": icao24.lower(),
        "callsign": _normalize_callsign(item.get("callsign")),
        "origin_icao": _str_param(item.get("estDepartureAirport")),
        "arrival_icao": _str_param(item.get("estArrivalAirport")) or airport_icao,
        "first_seen_utc": _unix_to_iso(first_seen),
        "last_seen_utc": _unix_to_iso(item.get("lastSeen")),
        "raw": _trim_raw(item),
        "ingested_at": now,
        "run_id": run_id,
    }


def _normalize_callsign(value: Any) -> str | None:
    text = _str_param(value)
    if not text:
        return None
    return text.strip()


def _date_from_unix(timestamp: int, timezone: str) -> str:
    tz = ZoneInfo(timezone)
    return datetime.fromtimestamp(timestamp, tz=UTC).astimezone(tz).date().isoformat()


def _unix_to_iso(value: Any) -> str | None:
    if value is None:
        return None
    try:
        ts = int(value)
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(ts, tz=UTC).isoformat()


def _trim_raw(item: dict[str, Any]) -> dict[str, Any]:
    keep = (
        "icao24",
        "callsign",
        "estDepartureAirport",
        "estArrivalAirport",
        "firstSeen",
        "lastSeen",
        "airport_icao",
        "flight_date",
    )
    return {k: item[k] for k in keep if k in item}


def _str_param(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() in {"none", "null"}:
        return None
    return s
