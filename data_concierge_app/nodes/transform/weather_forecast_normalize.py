"""Transform: normalize Open-Meteo daily forecast for the weather signal entity."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class WeatherForecastNormalizeNode(BaseNode):
    node_type = "transform.weather_forecast_normalize"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        geo_cell = str(self.params.get("geo_cell", "")).strip()
        if not geo_cell:
            raise ValueError("transform.weather_forecast_normalize requires 'geo_cell' param")

        daily = inputs.get("daily")
        if not isinstance(daily, dict):
            logger.warning("No Open-Meteo daily block to normalize")
            return {"records": [], "count": 0}

        times = daily.get("time") or []
        if not times:
            logger.warning("Open-Meteo daily.time is empty")
            return {"records": [], "count": 0}

        now = datetime.now(UTC).isoformat()
        as_of_date = date.today().isoformat()
        center_lat = _optional_float(inputs.get("center_lat")) or _optional_float(self.params.get("center_lat"))
        center_lon = _optional_float(inputs.get("center_lon")) or _optional_float(self.params.get("center_lon"))
        tz = inputs.get("timezone")

        records: list[dict[str, Any]] = []
        for i, day_s in enumerate(times):
            forecast_date = _date_only(str(day_s))
            if not forecast_date:
                continue

            records.append(
                {
                    "source_system": "openmeteo",
                    "source_id": forecast_date,
                    "geo_cell": geo_cell,
                    "forecast_date": forecast_date,
                    "as_of_date": as_of_date,
                    "center_lat": center_lat,
                    "center_lon": center_lon,
                    "timezone": str(tz) if tz is not None else None,
                    "temp_max_c": _daily_value(daily, "temperature_2m_max", i),
                    "temp_min_c": _daily_value(daily, "temperature_2m_min", i),
                    "precip_mm": _daily_value(daily, "precipitation_sum", i),
                    "precip_prob_pct": _daily_value(daily, "precipitation_probability_max", i),
                    "weather_code": _daily_int(daily, "weathercode", i),
                    "wind_max_kmh": _daily_value(daily, "windspeed_10m_max", i),
                    "raw": _day_raw(daily, i),
                    "ingested_at": now,
                    "run_id": ctx.run_id,
                }
            )

        logger.info(
            "Normalized %d weather forecast records for geo_cell %s",
            len(records),
            geo_cell,
        )
        return {"records": records, "count": len(records)}


def _date_only(value: str) -> str | None:
    if not value:
        return None
    return value[:10] if len(value) >= 10 else value


def _daily_value(daily: dict[str, Any], key: str, index: int) -> float | None:
    series = daily.get(key)
    if not isinstance(series, list) or index >= len(series):
        return None
    val = series[index]
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _daily_int(daily: dict[str, Any], key: str, index: int) -> int | None:
    val = _daily_value(daily, key, index)
    if val is None:
        return None
    return int(val)


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _day_raw(daily: dict[str, Any], index: int) -> dict[str, Any]:
    out: dict[str, Any] = {"time": _date_only(str((daily.get("time") or [""])[index]))}
    for key in (
        "temperature_2m_max",
        "temperature_2m_min",
        "precipitation_sum",
        "precipitation_probability_max",
        "weathercode",
        "windspeed_10m_max",
    ):
        series = daily.get(key)
        if isinstance(series, list) and index < len(series):
            out[key] = series[index]
    return out
