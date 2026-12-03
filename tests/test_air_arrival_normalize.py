from __future__ import annotations

import pytest

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.transform.air_arrival_normalize import AirArrivalNormalizeNode


@pytest.mark.asyncio
async def test_air_arrival_normalize_maps_opensky_flights() -> None:
    node = AirArrivalNormalizeNode()
    node.params = {"geo_cell": "south_florida", "timezone": "America/New_York"}

    ctx = RunContext(
        run_id="run-test-001",
        pipeline_id="pipe-1",
        pipeline_name="south_florida_air_arrivals",
        params={"geo_cell": "south_florida"},
    )

    result = await node.execute(
        ctx,
        {
            "timezone": "America/New_York",
            "flights": [
                {
                    "airport_icao": "KMIA",
                    "flight_date": "2024-01-15",
                    "icao24": "abc123",
                    "callsign": "AAL100  ",
                    "estDepartureAirport": "KJFK",
                    "estArrivalAirport": "KMIA",
                    "firstSeen": 1705330800,
                    "lastSeen": 1705334400,
                },
                {
                    "airport_icao": "KFLL",
                    "flight_date": "2024-01-15",
                    "icao24": "def456",
                    "callsign": "DAL200",
                    "estDepartureAirport": "KATL",
                    "estArrivalAirport": "KFLL",
                    "firstSeen": 1705338000,
                    "lastSeen": 1705341600,
                },
            ],
        },
    )

    assert result["count"] == 2
    mia, fll = result["records"]
    assert mia["source_system"] == "opensky"
    assert mia["source_id"] == "KMIA:abc123:1705330800"
    assert mia["geo_cell"] == "south_florida"
    assert mia["airport_icao"] == "KMIA"
    assert mia["flight_date"] == "2024-01-15"
    assert mia["icao24"] == "abc123"
    assert mia["callsign"] == "AAL100"
    assert mia["origin_icao"] == "KJFK"
    assert mia["arrival_icao"] == "KMIA"
    assert mia["first_seen_utc"] is not None
    assert mia["run_id"] == "run-test-001"

    assert fll["airport_icao"] == "KFLL"
    assert fll["source_id"] == "KFLL:def456:1705338000"


@pytest.mark.asyncio
async def test_air_arrival_normalize_skips_incomplete_flights() -> None:
    node = AirArrivalNormalizeNode()
    node.params = {"geo_cell": "south_florida"}

    ctx = RunContext(
        run_id="run-2",
        pipeline_id="p",
        pipeline_name="south_florida_air_arrivals",
        params={},
    )

    result = await node.execute(
        ctx,
        {
            "flights": [
                {"airport_icao": "KMIA", "icao24": "abc123"},
                {"airport_icao": "KMIA", "firstSeen": 1705330800},
            ]
        },
    )

    assert result["count"] == 0
