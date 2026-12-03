"""Batch ICS feed fetch and parse orchestration."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from data_concierge_app.engine.record_progress import RecordProgress
from data_concierge_app.integrations.civic.ics_fetch import fetch_ics_feed
from data_concierge_app.integrations.civic.ics_parse import parse_ics_content
from data_concierge_app.integrations.civic.ics_sources import IcsFeedQuery
from data_concierge_app.integrations.rate_limit import AsyncRateLimiter

logger = logging.getLogger(__name__)

DEFAULT_HORIZON_MONTHS = 24
DEFAULT_PROGRESS_LOG_EVERY = 25


async def fetch_and_parse_feeds(
    feeds: list[IcsFeedQuery],
    *,
    horizon_months: int = DEFAULT_HORIZON_MONTHS,
    rate_limiter: AsyncRateLimiter | None = None,
    progress_log_every: int = DEFAULT_PROGRESS_LOG_EVERY,
) -> dict[str, Any]:
    if not feeds:
        return {
            "events": [],
            "count": 0,
            "feeds_scheduled": 0,
            "feeds_succeeded": 0,
            "feeds_failed": 0,
            "events_before_dedup": 0,
            "failures": [],
        }

    progress = RecordProgress(total=len(feeds), label="ICS feed batch", log_every=progress_log_every)
    all_events: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    feeds_succeeded = 0
    feeds_failed = 0
    events_before_dedup = 0

    async with httpx.AsyncClient(
        timeout=60.0,
        follow_redirects=True,
        headers={"User-Agent": "data-concierge-civic-ics/1.0", "Accept": "text/calendar, application/ics, */*"},
    ) as client:
        for query in feeds:
            if rate_limiter is not None:
                await rate_limiter.acquire()

            result = await fetch_ics_feed(query.url, feed_id=query.feed_id, client=client)
            if result.content is None:
                feeds_failed += 1
                failures.append(
                    {
                        "feed_id": query.feed_id,
                        "url": query.url,
                        "city": query.city,
                        "state": query.state,
                        "error": result.error or "unknown",
                        "status_code": result.status_code,
                    }
                )
                progress.tick(f"feed={query.feed_id} failed")
                continue

            parsed = parse_ics_content(
                result.content,
                feed_id=query.feed_id,
                feed_url=query.url,
                city=query.city,
                state=query.state,
                geo_cell=query.geo_cell,
                category=query.category,
                horizon_months=horizon_months,
            )
            events_before_dedup += len(parsed)
            all_events.extend(parsed)
            feeds_succeeded += 1
            progress.tick(f"feed={query.feed_id} events={len(parsed)}")

    progress.finish(f"events={len(all_events)} feeds_ok={feeds_succeeded} feeds_fail={feeds_failed}")

    deduped = _dedupe_events(all_events)
    return {
        "events": deduped,
        "count": len(deduped),
        "feeds_scheduled": len(feeds),
        "feeds_succeeded": feeds_succeeded,
        "feeds_failed": feeds_failed,
        "events_before_dedup": events_before_dedup,
        "failures": failures,
    }


def _dedupe_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str]] = set()
    out: list[dict[str, Any]] = []
    for event in events:
        key = (
            str(event.get("geo_cell", "")),
            str(event.get("source_id", "")),
            str(event.get("instance_date", "")),
        )
        if not key[0] or not key[1] or not key[2]:
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(event)
    return out
