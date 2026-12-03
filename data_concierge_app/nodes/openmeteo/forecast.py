"""Open-Meteo daily forecast node (geo_cell center point, up to 16 days)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from data_concierge_app.config_resolver import get_effective_settings
from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)

_FORECAST_PATH = "/v1/forecast"
_DEFAULT_FORECAST_DAYS = 14
_MAX_FORECAST_DAYS = 16
_DAILY_VARIABLES = (
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "weathercode",
    "windspeed_10m_max",
)


class OpenMeteoForecastNode(BaseNode):
    node_type = "openmeteo.forecast"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        settings = get_effective_settings()

        center_lat = _float_param(self.params.get("center_lat"))
        center_lon = _float_param(self.params.get("center_lon"))
        if center_lat is None or center_lon is None:
            raise ValueError("openmeteo.forecast requires center_lat and center_lon params")

        forecast_days = _int_param(self.params.get("forecast_days")) or _DEFAULT_FORECAST_DAYS
        forecast_days = max(1, min(forecast_days, _MAX_FORECAST_DAYS))

        timezone = _str_param(self.params.get("timezone")) or "auto"
        geo_cell = _str_param(self.params.get("geo_cell")) or ""

        base_url = (settings.OPENMETEO_BASE_URL or "https://api.open-meteo.com").rstrip("/")
        url = f"{base_url}{_FORECAST_PATH}"

        query: dict[str, Any] = {
            "latitude": center_lat,
            "longitude": center_lon,
            "daily": ",".join(_DAILY_VARIABLES),
            "forecast_days": forecast_days,
            "timezone": timezone,
        }

        data = await _get_with_retry(url, query)
        daily = data.get("daily")
        if not isinstance(daily, dict):
            raise ValueError("Open-Meteo response missing daily forecast block")

        day_count = len(daily.get("time") or [])
        logger.info(
            "Open-Meteo forecast for %.4f,%.4f: %d days (geo_cell=%s)",
            center_lat,
            center_lon,
            day_count,
            geo_cell or "n/a",
        )
        return {
            "daily": daily,
            "count": day_count,
            "geo_cell": geo_cell,
            "center_lat": center_lat,
            "center_lon": center_lon,
            "timezone": data.get("timezone"),
            "forecast_days": forecast_days,
        }


async def _get_with_retry(
    url: str,
    params: dict[str, Any],
    max_attempts: int = 4,
) -> dict[str, Any]:
    delay = 1.0
    last_exc: Exception | None = None
    async with httpx.AsyncClient(timeout=60.0) as client:
        for attempt in range(max_attempts):
            try:
                resp = await client.get(url, params=params)
                if resp.status_code == 429 and attempt < max_attempts - 1:
                    await asyncio.sleep(delay)
                    delay *= 2
                    continue
                resp.raise_for_status()
                body = resp.json()
                if not isinstance(body, dict):
                    raise ValueError("Open-Meteo response is not a JSON object")
                return body
            except httpx.HTTPStatusError as e:
                last_exc = e
                if e.response.status_code == 429 and attempt < max_attempts - 1:
                    await asyncio.sleep(delay)
                    delay *= 2
                    continue
                raise
    if last_exc:
        raise last_exc
    return {}


def _float_param(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_param(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _str_param(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() in {"none", "null"}:
        return None
    return s
