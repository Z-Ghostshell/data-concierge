"""OpenSky Network airport arrivals node."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from data_concierge_app.config_resolver import get_effective_settings
from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode
from data_concierge_app.nodes.opensky.auth import opensky_basic_auth

logger = logging.getLogger(__name__)

_ARRIVAL_PATH = "/flights/arrival"
_DEFAULT_TIMEZONE = "America/New_York"


def day_bounds_unix(
    flight_date: str | None,
    timezone: str,
    *,
    now: datetime | None = None,
) -> tuple[int, int, str]:
    """Return begin/end Unix timestamps for a calendar day in the given timezone."""
    tz = ZoneInfo(timezone)
    if flight_date:
        target = date.fromisoformat(flight_date.strip())
    else:
        reference = now.astimezone(tz) if now else datetime.now(tz)
        target = reference.date() - timedelta(days=1)

    start = datetime(target.year, target.month, target.day, 0, 0, 0, tzinfo=tz)
    end = datetime(target.year, target.month, target.day, 23, 59, 59, tzinfo=tz)
    return int(start.timestamp()), int(end.timestamp()), target.isoformat()


def parse_airport_icaos(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        parts = [str(item).strip().upper() for item in value if str(item).strip()]
    else:
        parts = [part.strip().upper() for part in str(value).split(",") if part.strip()]
    return parts


class OpenSkyArrivalsNode(BaseNode):
    node_type = "opensky.arrivals"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        settings = get_effective_settings()
        username, password = opensky_basic_auth(settings)

        geo_cell = _str_param(self.params.get("geo_cell")) or ""
        airport_icaos = parse_airport_icaos(self.params.get("airport_icaos"))
        if not airport_icaos:
            raise ValueError("opensky.arrivals requires airport_icaos param")

        timezone = _str_param(self.params.get("timezone")) or _DEFAULT_TIMEZONE
        flight_date_param = _str_param(self.params.get("flight_date"))
        begin, end, flight_date = day_bounds_unix(flight_date_param, timezone)

        base_url = (settings.OPENSKY_BASE_URL or "https://opensky-network.org/api").rstrip("/")
        url = f"{base_url}{_ARRIVAL_PATH}"

        flights: list[dict[str, Any]] = []
        for airport_icao in airport_icaos:
            batch = await _fetch_arrivals(
                url,
                airport_icao,
                begin,
                end,
                auth=(username, password),
            )
            for item in batch:
                flights.append(
                    {
                        "airport_icao": airport_icao,
                        "flight_date": flight_date,
                        **item,
                    }
                )

        logger.info(
            "OpenSky arrivals for %s on %s: %d flights (geo_cell=%s)",
            ",".join(airport_icaos),
            flight_date,
            len(flights),
            geo_cell or "n/a",
        )
        return {
            "flights": flights,
            "count": len(flights),
            "geo_cell": geo_cell,
            "airport_icaos": airport_icaos,
            "flight_date": flight_date,
            "begin": begin,
            "end": end,
            "timezone": timezone,
        }


async def _fetch_arrivals(
    url: str,
    airport_icao: str,
    begin: int,
    end: int,
    *,
    auth: tuple[str, str],
    max_attempts: int = 4,
) -> list[dict[str, Any]]:
    params = {"airport": airport_icao, "begin": begin, "end": end}
    delay = 1.0
    last_exc: Exception | None = None

    async with httpx.AsyncClient(timeout=60.0) as client:
        for attempt in range(max_attempts):
            try:
                resp = await client.get(url, params=params, auth=auth)
                if resp.status_code == 404:
                    return []
                if resp.status_code == 429 and attempt < max_attempts - 1:
                    await asyncio.sleep(delay)
                    delay *= 2
                    continue
                resp.raise_for_status()
                body = resp.json()
                if not isinstance(body, list):
                    raise ValueError("OpenSky arrivals response is not a JSON array")
                return [item for item in body if isinstance(item, dict)]
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if exc.response.status_code == 429 and attempt < max_attempts - 1:
                    await asyncio.sleep(delay)
                    delay *= 2
                    continue
                raise

    if last_exc:
        raise last_exc
    return []


def _str_param(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() in {"none", "null"}:
        return None
    return s
