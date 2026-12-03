from __future__ import annotations

from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.opensky.arrivals import (
    OpenSkyArrivalsNode,
    day_bounds_unix,
    parse_airport_icaos,
)
from data_concierge_app.settings import Settings


def test_parse_airport_icaos_splits_and_uppercases() -> None:
    assert parse_airport_icaos("KMIA,KFLL") == ["KMIA", "KFLL"]
    assert parse_airport_icaos(["kmia", " kfll "]) == ["KMIA", "KFLL"]
    assert parse_airport_icaos("") == []


def test_day_bounds_unix_explicit_flight_date() -> None:
    begin, end, flight_date = day_bounds_unix("2024-01-15", "America/New_York")
    assert flight_date == "2024-01-15"
    tz = ZoneInfo("America/New_York")
    start = datetime(2024, 1, 15, 0, 0, 0, tzinfo=tz)
    finish = datetime(2024, 1, 15, 23, 59, 59, tzinfo=tz)
    assert begin == int(start.timestamp())
    assert end == int(finish.timestamp())


def test_day_bounds_unix_defaults_to_previous_day() -> None:
    now = datetime(2024, 1, 16, 12, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    begin, end, flight_date = day_bounds_unix(None, "America/New_York", now=now)
    assert flight_date == "2024-01-15"
    tz = ZoneInfo("America/New_York")
    start = datetime(2024, 1, 15, 0, 0, 0, tzinfo=tz)
    finish = datetime(2024, 1, 15, 23, 59, 59, tzinfo=tz)
    assert begin == int(start.timestamp())
    assert end == int(finish.timestamp())


@pytest.mark.asyncio
async def test_opensky_arrivals_node_loops_airports() -> None:
    node = OpenSkyArrivalsNode()
    node.params = {
        "geo_cell": "south_florida",
        "airport_icaos": "KMIA,KFLL",
        "flight_date": "2024-01-15",
        "timezone": "America/New_York",
    }

    ctx = RunContext(
        run_id="run-test",
        pipeline_id="pipe-1",
        pipeline_name="south_florida_air_arrivals",
        params={},
    )

    settings = Settings(
        OPENSKY_USERNAME="user@example.com",
        OPENSKY_PASSWORD="secret",
    )

    async def fake_fetch(
        url: str,
        airport_icao: str,
        begin: int,
        end: int,
        *,
        auth: tuple[str, str],
        max_attempts: int = 4,
    ) -> list[dict]:
        assert auth == ("user@example.com", "secret")
        if airport_icao == "KMIA":
            return [{"icao24": "abc123", "firstSeen": 1705330800, "lastSeen": 1705334400}]
        return [{"icao24": "def456", "firstSeen": 1705338000, "lastSeen": 1705341600}]

    with (
        patch(
            "data_concierge_app.nodes.opensky.arrivals.get_effective_settings",
            return_value=settings,
        ),
        patch(
            "data_concierge_app.nodes.opensky.arrivals._fetch_arrivals",
            side_effect=fake_fetch,
        ) as fetch_mock,
    ):
        result = await node.execute(ctx, {})

    assert fetch_mock.await_count == 2
    assert result["count"] == 2
    assert result["flight_date"] == "2024-01-15"
    assert result["flights"][0]["airport_icao"] == "KMIA"
    assert result["flights"][1]["airport_icao"] == "KFLL"


@pytest.mark.asyncio
async def test_fetch_arrivals_treats_404_as_empty() -> None:
    from data_concierge_app.nodes.opensky.arrivals import _fetch_arrivals

    class FakeResponse:
        status_code = 404

        def raise_for_status(self) -> None:
            raise AssertionError("404 should not raise")

    class FakeClient:
        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def get(self, *args: object, **kwargs: object) -> FakeResponse:
            return FakeResponse()

    with patch("data_concierge_app.nodes.opensky.arrivals.httpx.AsyncClient", return_value=FakeClient()):
        rows = await _fetch_arrivals(
            "https://opensky-network.org/api/flights/arrival",
            "KMIA",
            1,
            2,
            auth=("user", "pass"),
        )

    assert rows == []
