"""Civic ICS feed batch fetch node."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.integrations.civic.ics_feed_batch import DEFAULT_HORIZON_MONTHS, fetch_and_parse_feeds
from data_concierge_app.integrations.civic.ics_sources import (
    load_civic_event_sources,
    resolve_feed_limit,
    resolve_feed_offset,
    slice_feed_queries,
)
from data_concierge_app.integrations.rate_limit import build_rate_limiter
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)

DEFAULT_MAX_REQUESTS_PER_HOUR = 2000
DEFAULT_PROGRESS_LOG_EVERY = 25


class CivicIcsFeedBatchNode(BaseNode):
    node_type = "civic.ics_feed_batch"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        sources_registry = _str_param(self.params.get("sources_registry")) or _str_param(ctx.params.get("sources_registry"))
        if not sources_registry:
            raise ValueError("civic.ics_feed_batch requires sources_registry")

        all_feeds = load_civic_event_sources(sources_registry)
        offset = resolve_feed_offset(self.params.get("offset") if "offset" in self.params else ctx.params.get("offset"))
        limit_raw = self.params.get("limit") if "limit" in self.params else ctx.params.get("limit", -1)
        process_limit = resolve_feed_limit(limit_raw)
        sliced = slice_feed_queries(all_feeds, offset=offset, limit=process_limit)

        horizon_months = _int_param(
            self.params.get("horizon_months") if "horizon_months" in self.params else ctx.params.get("horizon_months"),
            default=DEFAULT_HORIZON_MONTHS,
        )
        max_requests_per_hour = _int_param(
            self.params.get("max_requests_per_hour"),
            default=_int_param(ctx.params.get("max_requests_per_hour"), default=DEFAULT_MAX_REQUESTS_PER_HOUR),
        )
        progress_log_every = _int_param(
            self.params.get("progress_log_every"),
            default=_int_param(ctx.params.get("progress_log_every"), default=DEFAULT_PROGRESS_LOG_EVERY),
        )
        fail_on_zero_success = _bool_param(
            self.params.get("fail_on_zero_success"),
            default=_bool_param(ctx.params.get("fail_on_zero_success"), default=False),
        )
        rate_limiter = build_rate_limiter(max_requests_per_hour)

        summary: dict[str, Any] = {
            "sources_registry": sources_registry,
            "feeds_in_registry": len(all_feeds),
            "feeds_scheduled": len(sliced),
            "limit": process_limit if process_limit is not None else -1,
            "offset": offset,
            "horizon_months": horizon_months,
            "max_requests_per_hour": max_requests_per_hour if rate_limiter is not None else 0,
            "progress_log_every": progress_log_every,
        }

        if not sliced:
            return {"events": [], "count": 0, "summary": summary}

        result = await fetch_and_parse_feeds(
            sliced,
            horizon_months=horizon_months,
            rate_limiter=rate_limiter,
            progress_log_every=progress_log_every,
        )
        summary.update(
            {
                "feeds_succeeded": result.get("feeds_succeeded", 0),
                "feeds_failed": result.get("feeds_failed", 0),
                "events_before_dedup": result.get("events_before_dedup", 0),
                "failures": result.get("failures", []),
            }
        )

        if fail_on_zero_success and result.get("count", 0) == 0 and sliced:
            raise ValueError("civic ICS batch produced zero events")

        logger.info(
            "civic ICS batch complete feeds=%s events=%s failed=%s",
            summary.get("feeds_scheduled"),
            result.get("count"),
            summary.get("feeds_failed"),
        )
        return {
            "events": result.get("events", []),
            "count": result.get("count", 0),
            "summary": summary,
        }


def _str_param(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() in {"none", "null"}:
        return None
    return s


def _int_param(value: Any, *, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _bool_param(value: Any, *, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in {"1", "true", "yes", "on"}:
        return True
    if s in {"0", "false", "no", "off"}:
        return False
    return default
