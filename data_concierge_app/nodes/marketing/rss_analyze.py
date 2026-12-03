"""RSS analysis LLM node."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.assemble import assemble_rss_analysis_output
from data_concierge_app.marketing.llm import call_marketing_llm
from data_concierge_app.marketing.models.rss import RssFeedAnalysisLlmResponse
from data_concierge_app.marketing.prompts import build_rss_analysis_prompt
from data_concierge_app.marketing.strategy import resolve_strategy
from data_concierge_app.nodes.base import BaseNode
from data_concierge_app.nodes.rss.feed_collect import RssFeedCollectNode

logger = logging.getLogger(__name__)


class MarketingRssAnalyzeNode(BaseNode):
    """Analyze RSS items against a strategy goal using structured LLM output."""

    node_type = "marketing.rss_analyze"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        strategy = resolve_strategy(ctx)
        items = RssFeedCollectNode.items_from_inputs(inputs)

        prompt = build_rss_analysis_prompt(strategy, items)
        messages = [
            {"role": "system", "content": "You are a marketing analyst. Respond with valid JSON only."},
            {"role": "user", "content": prompt},
        ]

        temperature = float(self.params.get("temperature", strategy.ai.temperature))
        max_output_tokens = self.params.get("max_output_tokens", strategy.ai.max_output_tokens)
        model_id = self.params.get("model_id") or strategy.ai.model_id

        llm_response = await call_marketing_llm(
            messages,
            RssFeedAnalysisLlmResponse,
            model_id=str(model_id),
            temperature=temperature,
            max_output_tokens=int(max_output_tokens) if max_output_tokens else None,
        )

        output = assemble_rss_analysis_output(strategy, items, llm_response)
        output_dict = output.model_dump(mode="json")

        return {
            "output": output_dict,
            "summary": output.summary,
            "relevant_items_count": len(output.relevant_items),
        }
