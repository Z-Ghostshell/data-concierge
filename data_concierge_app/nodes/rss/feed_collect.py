"""RSS feed collection node."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.models.rss import RssItemSummary
from data_concierge_app.marketing.rss_collect import collect_rss_items
from data_concierge_app.marketing.strategy import resolve_strategy
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class RssFeedCollectNode(BaseNode):
    """Fetch RSS/Atom feeds and pass normalized items to downstream analyze nodes."""

    node_type = "rss.feed_collect"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        strategy = resolve_strategy(ctx)
        max_prompt_tokens = self.params.get("max_prompt_tokens")
        if max_prompt_tokens is not None:
            max_prompt_tokens = int(max_prompt_tokens)

        items = collect_rss_items(strategy, max_prompt_tokens=max_prompt_tokens)
        item_dicts = [i.model_dump(mode="json") for i in items]

        return {
            "rss_items": item_dicts,
            "total_items_fetched": len(items),
            "strategy_name": strategy.metadata.name,
            "strategy_type": strategy.metadata.type,
        }

    @staticmethod
    def items_from_inputs(inputs: dict[str, Any]) -> list[RssItemSummary]:
        raw = inputs.get("rss_items", [])
        return [RssItemSummary.model_validate(i) for i in raw]
