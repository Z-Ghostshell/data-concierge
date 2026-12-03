from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.assemble import assemble_rss_analysis_output
from data_concierge_app.marketing.models.rss import RssFeedAnalysisLlmResponse, RssItemSummary
from data_concierge_app.marketing.models.strategy import PipelineStrategy
from data_concierge_app.nodes.marketing.rss_analyze import MarketingRssAnalyzeNode


def _strategy() -> PipelineStrategy:
    return PipelineStrategy.model_validate(
        {
            "metadata": {"name": "test", "type": "rss-analysis"},
            "sources": [{"name": "F", "url": "https://example.com/f.rss"}],
            "prompt_instruction": "Find insights",
        }
    )


def test_assemble_rss_analysis_sorts_by_score() -> None:
    items = [RssItemSummary(source_name="F", title="A", link="https://a")]
    llm = RssFeedAnalysisLlmResponse(
        summary="Overall",
        relevant_items=[
            {"title": "Low", "relevance_score": 40},
            {"title": "High", "relevance_score": 90},
        ],
    )
    out = assemble_rss_analysis_output(_strategy(), items, llm)
    assert out.relevant_items[0].title == "High"
    assert out.summary == "Overall"


@pytest.mark.asyncio
@patch("data_concierge_app.nodes.marketing.rss_analyze.call_marketing_llm", new_callable=AsyncMock)
async def test_marketing_rss_analyze_node(mock_llm: AsyncMock) -> None:
    mock_llm.return_value = RssFeedAnalysisLlmResponse(
        summary="Done",
        relevant_items=[{"title": "Item", "relevance_score": 75, "source_name": "F"}],
    )
    ctx = RunContext(
        run_id="run-1",
        pipeline_id="pipe-1",
        pipeline_name="rss_content_analysis",
        params={
            "sources": [{"name": "F", "url": "https://example.com/f.rss"}],
            "prompt_instruction": "Goal",
            "metadata": {"name": "s", "type": "rss-analysis"},
        },
    )
    node = MarketingRssAnalyzeNode()
    node.params = {}
    inputs = {
        "rss_items": [
            {
                "source_name": "F",
                "title": "T",
                "link": "https://x",
                "published": "",
                "summary": "s",
            }
        ]
    }
    result = await node.execute(ctx, inputs)
    assert result["relevant_items_count"] == 1
    assert result["output"]["summary"] == "Done"
    mock_llm.assert_awaited_once()
