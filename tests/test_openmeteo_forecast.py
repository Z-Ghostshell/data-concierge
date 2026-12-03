from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.openmeteo.forecast import OpenMeteoForecastNode
from data_concierge_app.settings import Settings


@pytest.mark.asyncio
async def test_openmeteo_forecast_fetches_daily_block() -> None:
    node = OpenMeteoForecastNode()
    node.params = {
        "geo_cell": "8f2a1072b59ffff",
        "center_lat": 25.76,
        "center_lon": -80.19,
        "forecast_days": 14,
        "timezone": "America/New_York",
    }

    ctx = RunContext(
        run_id="run-1",
        pipeline_id="p",
        pipeline_name="weather_forecast_ingest",
        params={},
    )

    api_body = {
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

    settings = Settings(OPENMETEO_BASE_URL="https://api.open-meteo.com")

    with (
        patch(
            "data_concierge_app.nodes.openmeteo.forecast.get_effective_settings",
            return_value=settings,
        ),
        patch(
            "data_concierge_app.nodes.openmeteo.forecast._get_with_retry",
            new_callable=AsyncMock,
            return_value=api_body,
        ),
    ):
        result = await node.execute(ctx, {})

    assert result["count"] == 2
    assert result["geo_cell"] == "8f2a1072b59ffff"
    assert result["daily"]["time"][0] == "2026-06-01"
    assert result["timezone"] == "America/New_York"
    assert result["forecast_days"] == 14


@pytest.mark.asyncio
async def test_openmeteo_forecast_clamps_forecast_days() -> None:
    node = OpenMeteoForecastNode()
    node.params = {
        "geo_cell": "cell-1",
        "center_lat": 26.0,
        "center_lon": -80.0,
        "forecast_days": 99,
    }

    ctx = RunContext(run_id="r", pipeline_id="p", pipeline_name="w", params={})
    captured: list[dict] = []

    async def _capture(url: str, params: dict) -> dict:
        captured.append(params)
        return {"daily": {"time": []}}

    with (
        patch(
            "data_concierge_app.nodes.openmeteo.forecast.get_effective_settings",
            return_value=Settings(),
        ),
        patch(
            "data_concierge_app.nodes.openmeteo.forecast._get_with_retry",
            side_effect=_capture,
        ),
    ):
        result = await node.execute(ctx, {})

    assert result["forecast_days"] == 16
    assert captured[0]["forecast_days"] == 16
