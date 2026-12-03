"""Guided crawl with mocked HTTP and LLM."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from data_concierge_app.crawler.fetch import FetchResult
from data_concierge_app.crawler.models import (
    EntityExtractionLLMOut,
    LinkDiscoveryLLMOut,
    PageTypeSpec,
    SiteProfileLLMOut,
)
from data_concierge_app.crawler.orchestrator import run_guided_crawl

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
EXAMPLE_PRODUCT_SPEC = FIXTURES / "crawler_specs" / "example_product.yaml"

SAMPLE_HTML = b"""<html><body>
<a href="/products/a">A</a>
<h1>Widget</h1><p>Price: 9.99</p>
<img src="/img.png"/>
</body></html>"""


def _make_mock_fetcher():
    fetcher = MagicMock()
    fetcher.allowed_by_robots = AsyncMock(return_value=True)
    fetcher.fetch = AsyncMock(
        return_value=FetchResult(
            url="https://example.com/",
            final_url="https://example.com/",
            status=200,
            content=SAMPLE_HTML,
            content_type="text/html",
        )
    )
    fetcher.fetch_bytes = AsyncMock(return_value=(b"\x89PNG", "image/png"))
    return fetcher


@pytest.mark.asyncio
async def test_run_guided_crawl_mocked(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(tmp_path))
    from data_concierge_app.settings import get_settings

    get_settings.cache_clear()

    profile_out = SiteProfileLLMOut(
        domain="example.com",
        page_types=[
            PageTypeSpec(
                name="product",
                url_patterns=["example.com"],
                is_extraction_target=True,
            )
        ],
        target_page_types=["product"],
    )
    extract_out = EntityExtractionLLMOut(
        entities=[{"title": "Widget", "price": 9.99}],
        confidence=0.9,
    )
    links_out = LinkDiscoveryLLMOut(urls=["https://example.com/products/a"])

    with (
        patch("data_concierge_app.crawler.orchestrator.CrawlFetcher", return_value=_make_mock_fetcher()),
        patch(
            "data_concierge_app.crawler.learn.call_llm_structured_async",
            new_callable=AsyncMock,
            return_value=profile_out,
        ),
        patch(
            "data_concierge_app.crawler.extract.call_llm_structured_async",
            new_callable=AsyncMock,
            return_value=extract_out,
        ),
        patch(
            "data_concierge_app.crawler.discover.call_llm_structured_async",
            new_callable=AsyncMock,
            return_value=links_out,
        ),
    ):
        result = await run_guided_crawl(
            pipeline_id="p1",
            run_id="run1",
            pipeline_name="test",
            crawl_edges=["https://example.com/"],
            extraction_spec_path=str(EXAMPLE_PRODUCT_SPEC),
            max_depth=1,
            max_pages=5,
        )

    assert result["manifest_path"]
    assert result["pages_visited"] >= 1
    assert Path(result["manifest_path"]).exists()
