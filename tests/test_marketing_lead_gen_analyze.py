from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.assemble import assemble_lead_gen_output
from data_concierge_app.marketing.models.lead_gen import LeadGenLlmResponse
from data_concierge_app.marketing.models.rss import RssItemSummary
from data_concierge_app.marketing.models.strategy import PipelineStrategy
from data_concierge_app.nodes.marketing.lead_gen_analyze import MarketingLeadGenAnalyzeNode


def _strategy() -> PipelineStrategy:
    return PipelineStrategy.model_validate(
        {
            "metadata": {"name": "lg", "type": "lead-gen"},
            "sources": [{"name": "F", "url": "https://example.com/f.rss"}],
            "product": {
                "name": "Product",
                "description": "Desc",
                "key_features": ["a"],
            },
            "target_personas": [{"id": 1, "name": "Builder", "description": "dev"}],
            "max_communities": 1,
        }
    )


def test_assemble_lead_gen_truncates_communities() -> None:
    items = [RssItemSummary(source_name="F", title="T")]
    llm = LeadGenLlmResponse(
        communities=[
            {"name": "r/a", "relevance_score": 50, "actions": []},
            {"name": "r/b", "relevance_score": 90, "actions": []},
        ]
    )
    out = assemble_lead_gen_output(_strategy(), items, llm)
    assert len(out.communities) == 1
    assert out.communities[0].name == "r/b"


@pytest.mark.asyncio
@patch("data_concierge_app.nodes.marketing.lead_gen_analyze.call_marketing_llm", new_callable=AsyncMock)
async def test_marketing_lead_gen_analyze_node(mock_llm: AsyncMock) -> None:
    mock_llm.return_value = LeadGenLlmResponse(communities=[{"name": "r/startups", "relevance_score": 80, "actions": []}])
    ctx = RunContext(
        run_id="run-1",
        pipeline_id="pipe-1",
        pipeline_name="rss_lead_gen",
        params={
            "sources": [{"name": "F", "url": "https://example.com/f.rss"}],
            "product": {"name": "P", "description": "d"},
            "target_personas": [{"id": 1, "name": "U", "description": ""}],
            "metadata": {"name": "s", "type": "lead-gen"},
        },
    )
    node = MarketingLeadGenAnalyzeNode()
    node.params = {}
    inputs = {"rss_items": [{"source_name": "F", "title": "T", "link": "", "published": "", "summary": ""}]}
    result = await node.execute(ctx, inputs)
    assert result["communities_count"] == 1
    assert "r/startups" in result["output"]["communities"][0]["name"]
