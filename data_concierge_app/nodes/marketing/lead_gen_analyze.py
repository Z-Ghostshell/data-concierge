"""Lead generation LLM node."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.assemble import assemble_lead_gen_output
from data_concierge_app.marketing.llm import call_marketing_llm
from data_concierge_app.marketing.models.lead_gen import LeadGenLlmResponse
from data_concierge_app.marketing.prompts import build_lead_gen_prompt
from data_concierge_app.marketing.strategy import resolve_strategy
from data_concierge_app.nodes.base import BaseNode
from data_concierge_app.nodes.rss.feed_collect import RssFeedCollectNode

logger = logging.getLogger(__name__)


class MarketingLeadGenAnalyzeNode(BaseNode):
    """Discover communities and planned actions from RSS data."""

    node_type = "marketing.lead_gen_analyze"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        strategy = resolve_strategy(ctx)
        items = RssFeedCollectNode.items_from_inputs(inputs)

        prompt = build_lead_gen_prompt(strategy, items)
        messages = [
            {"role": "system", "content": "You are a marketing strategist. Respond with valid JSON only."},
            {"role": "user", "content": prompt},
        ]

        temperature = float(self.params.get("temperature", strategy.ai.temperature))
        max_output_tokens = self.params.get("max_output_tokens", strategy.ai.max_output_tokens)
        model_id = self.params.get("model_id") or strategy.ai.model_id

        llm_response = await call_marketing_llm(
            messages,
            LeadGenLlmResponse,
            model_id=str(model_id),
            temperature=temperature,
            max_output_tokens=int(max_output_tokens) if max_output_tokens else None,
        )

        output = assemble_lead_gen_output(strategy, items, llm_response)
        output_dict = output.model_dump(mode="json")

        return {
            "output": output_dict,
            "summary": output.summary.key_insights,
            "communities_count": len(output.communities),
        }
