from __future__ import annotations

from data_concierge_app.nodes.transform.civic_event_normalize import _normalize_event


def test_civic_event_normalize_signal_key() -> None:
    record = _normalize_event(
        {
            "title": "Parade",
            "source_id": "abc123",
            "geo_cell": "civic:austin-tx",
            "instance_date": "2026-07-04",
            "start_date": "2026-07-04",
            "event_status": "confirmed",
            "confidence": 0.9,
            "city": "Austin",
            "state": "TX",
            "feed_id": "test",
            "feed_url": "https://example.com/feed.ics",
            "series_uid": "uid@example.com",
        },
        run_id="run-1",
        ingested_at="2026-06-30T12:00:00+00:00",
    )
    assert record is not None
    assert record["signal_key"] == "civic:austin-tx:civic_ics:abc123:2026-07-04"
    assert record["source_system"] == "civic_ics"
