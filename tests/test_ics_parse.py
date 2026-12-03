from __future__ import annotations

from datetime import date
from pathlib import Path

from data_concierge_app.integrations.civic.ics_parse import parse_ics_content
from data_concierge_app.integrations.civic.ics_sources import geo_cell_for_city

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "civic"


def test_parse_single_event() -> None:
    content = (FIXTURES / "single_event.ics").read_bytes()
    events = parse_ics_content(
        content,
        feed_id="test_feed",
        feed_url="https://example.com/calendar.ics",
        city="New York",
        state="NY",
        geo_cell=geo_cell_for_city("New York", "NY"),
        category="parks",
        horizon_months=24,
        today=date(2026, 6, 1),
    )
    assert len(events) == 1
    event = events[0]
    assert event["title"] == "Summer Festival"
    assert event["event_status"] == "confirmed"
    assert event["confidence"] == 0.9
    assert event["start_date"] == "2026-07-15"
    assert event["venue"] == "Central Park"
    assert event["address"] == ["Central Park", "New York", "NY"]
    assert event["is_recurring"] is False


def test_parse_recurring_and_skip_cancelled() -> None:
    content = (FIXTURES / "recurring_and_cancelled.ics").read_bytes()
    events = parse_ics_content(
        content,
        feed_id="test_feed",
        feed_url="https://example.com/calendar.ics",
        city="Austin",
        state="TX",
        geo_cell=geo_cell_for_city("Austin", "TX"),
        category="cvb",
        horizon_months=24,
        today=date(2026, 6, 1),
    )
    titles = {e["title"] for e in events}
    assert "Farmers Market" in titles
    assert "Cancelled Parade" not in titles
    recurring = [e for e in events if e["title"] == "Farmers Market"]
    assert len(recurring) == 4
    assert all(e["event_status"] == "tentative" for e in recurring)
    assert all(e["confidence"] == 0.5 for e in recurring)
    assert all(e["is_recurring"] is True for e in recurring)
    instance_dates = sorted(e["instance_date"] for e in recurring)
    assert instance_dates == ["2026-07-03", "2026-07-10", "2026-07-17", "2026-07-24"]


def test_geo_cell_for_city_slug() -> None:
    assert geo_cell_for_city("New York", "NY") == "civic:new-york-ny"
    assert geo_cell_for_city("Miami Beach", "FL") == "civic:miami-beach-fl"
