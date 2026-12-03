from __future__ import annotations

import pytest

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.transform.weather_forecast_normalize import (
    WeatherForecastNormalizeNode,
)


@pytest.mark.asyncio
async def test_weather_forecast_normalize_expands_daily_series() -> None:
    node = WeatherForecastNormalizeNode()
    node.params = {
        "geo_cell": "8f2a1072b59ffff",
        "center_lat": 25.76,
        "center_lon": -80.19,
    }

    ctx = RunContext(
        run_id="run-1",
        pipeline_id="p",
        pipeline_name="weather_forecast_ingest",
        params={},
    )

    inputs = {
        "daily": {
            "time": ["2026-06-01", "2026-06-02"],
            "temperature_2m_max": [32.0, 31.0],
            "temperature_2m_min": [24.0, 23.5],
            "precipitation_sum": [0.0, 2.1],
            "precipitation_probability_max": [10, 55],
            "weathercode": [0, 61],
            "windspeed_10m_max": [12.0, 18.0],
        },
        "timezone": "America/New_York",
    }

    result = await node.execute(ctx, inputs)
    assert result["count"] == 2
    record = result["records"][0]
    assert record["source_system"] == "openmeteo"
    assert record["source_id"] == "2026-06-01"
    assert record["forecast_date"] == "2026-06-01"
    assert record["geo_cell"] == "8f2a1072b59ffff"
    assert record["temp_max_c"] == 32.0
    assert record["weather_code"] == 0
    assert record["timezone"] == "America/New_York"
    assert record["run_id"] == "run-1"


@pytest.mark.asyncio
async def test_weather_forecast_normalize_requires_geo_cell() -> None:
    node = WeatherForecastNormalizeNode()
    node.params = {"geo_cell": ""}

    ctx = RunContext(run_id="r", pipeline_id="p", pipeline_name="w", params={})
    with pytest.raises(ValueError, match="geo_cell"):
        await node.execute(ctx, {"daily": {"time": ["2026-06-01"]}})
