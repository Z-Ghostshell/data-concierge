"""RSS feed collection."""

from __future__ import annotations

import logging

import feedparser
import requests

from data_concierge_app import __version__
from data_concierge_app.marketing.budget import TokenBudget, estimate_tokens
from data_concierge_app.marketing.models.rss import RssItemSummary
from data_concierge_app.marketing.models.strategy import PipelineStrategy

logger = logging.getLogger(__name__)

_RSS_USER_AGENT = f"DataConcierge/{__version__}"
_HTTP_TIMEOUT = 15


def _fetch_feed(url: str) -> feedparser.FeedParserDict:
    resp = requests.get(url, headers={"User-Agent": _RSS_USER_AGENT}, timeout=_HTTP_TIMEOUT)
    resp.raise_for_status()
    return feedparser.parse(resp.text)


def collect_rss_items(
    strategy: PipelineStrategy,
    *,
    max_prompt_tokens: int | None = None,
) -> list[RssItemSummary]:
    budget = TokenBudget(max_prompt_tokens or strategy.ai.max_prompt_tokens)
    all_items: list[RssItemSummary] = []

    for source in strategy.sources:
        try:
            feed = _fetch_feed(source.url)
        except Exception as exc:
            logger.warning("Error fetching %s: %s", source.name, exc)
            continue

        if feed.bozo and not feed.entries:
            logger.warning("Parse error for %s: %s", source.name, feed.bozo_exception)
            continue

        for entry in feed.entries[: source.max_items]:
            item = RssItemSummary(
                source_name=source.name,
                title=entry.get("title", "(no title)"),
                link=entry.get("link", ""),
                published=entry.get("published", entry.get("updated", "")),
                summary=(entry.get("summary", "") or "")[:500],
            )
            item_tokens = estimate_tokens(f"{item.title} {item.summary}")
            if not budget.fits(item_tokens):
                logger.info("Token budget exhausted during RSS collection (%s)", budget)
                break
            budget.consume(item_tokens)
            all_items.append(item)

    logger.info("Collected %d RSS items from %d sources", len(all_items), len(strategy.sources))
    return all_items
