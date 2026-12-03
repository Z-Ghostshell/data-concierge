from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.models.strategy import PipelineStrategy
from data_concierge_app.marketing.rss_collect import collect_rss_items
from data_concierge_app.nodes.rss.feed_collect import RssFeedCollectNode

FIXTURE_RSS = Path(__file__).parent / "fixtures" / "sample_rss.xml"


def _strategy() -> PipelineStrategy:
    return PipelineStrategy.model_validate(
        {
            "metadata": {"name": "test", "type": "rss-analysis"},
            "sources": [{"name": "Test Feed", "url": "https://example.com/feed.rss", "max_items": 10}],
            "prompt_instruction": "Analyze",
        }
    )


@patch("data_concierge_app.marketing.rss_collect.requests.get")
def test_collect_rss_items(mock_get: MagicMock) -> None:
    mock_resp = MagicMock()
    mock_resp.text = FIXTURE_RSS.read_text(encoding="utf-8")
    mock_resp.raise_for_status = MagicMock()
    mock_get.return_value = mock_resp

    items = collect_rss_items(_strategy(), max_prompt_tokens=100_000)
    assert len(items) == 2
    assert items[0].title == "First Post"
    assert items[0].link == "https://example.com/1"


@pytest.mark.asyncio
@patch("data_concierge_app.marketing.rss_collect.requests.get")
async def test_rss_feed_collect_node(mock_get: MagicMock) -> None:
    mock_resp = MagicMock()
    mock_resp.text = FIXTURE_RSS.read_text(encoding="utf-8")
    mock_resp.raise_for_status = MagicMock()
    mock_get.return_value = mock_resp

    ctx = RunContext(
        run_id="run-1",
        pipeline_id="pipe-1",
        pipeline_name="rss_content_analysis",
        params={
            "sources": [{"name": "Test Feed", "url": "https://example.com/feed.rss"}],
            "prompt_instruction": "Goal",
            "metadata": {"name": "s", "type": "rss-analysis"},
        },
    )
    node = RssFeedCollectNode()
    node.params = {}
    result = await node.execute(ctx, {})
    assert result["total_items_fetched"] == 2
    assert len(result["rss_items"]) == 2
