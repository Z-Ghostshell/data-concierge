"""Guided LLM site crawl node."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.crawler.orchestrator import run_guided_crawl
from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class GuidedExtractNode(BaseNode):
    node_type = "crawler.guided_extract"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        crawl_edges = ctx.params.get("crawl_edges")
        if not crawl_edges:
            crawl_edges = self.params.get("crawl_edges")
        if isinstance(crawl_edges, str):
            crawl_edges = [crawl_edges]
        if not crawl_edges:
            raise ValueError("crawler.guided_extract requires crawl_edges in run context")

        spec_path = self.params.get("extraction_spec_path") or ctx.params.get("extraction_spec_path")
        if not spec_path:
            raise ValueError("crawler.guided_extract requires extraction_spec_path")

        max_depth = ctx.params.get("max_depth", self.params.get("max_depth"))
        max_pages = ctx.params.get("max_pages", self.params.get("max_pages"))
        same_domain = ctx.params.get("same_domain_only", self.params.get("same_domain_only", True))

        if isinstance(max_depth, str) and max_depth.isdigit():
            max_depth = int(max_depth)
        if isinstance(max_pages, str) and max_pages.isdigit():
            max_pages = int(max_pages)
        if isinstance(same_domain, str):
            same_domain = same_domain.lower() in ("true", "1", "yes")

        logger.info(
            "Starting guided crawl: %d seeds, spec=%s, max_depth=%s, max_pages=%s",
            len(crawl_edges),
            spec_path,
            max_depth,
            max_pages,
        )

        result = await run_guided_crawl(
            pipeline_id=ctx.pipeline_id,
            run_id=ctx.run_id,
            pipeline_name=ctx.pipeline_name,
            crawl_edges=list(crawl_edges),
            extraction_spec_path=str(spec_path),
            max_depth=int(max_depth) if max_depth is not None else None,
            max_pages=int(max_pages) if max_pages is not None else None,
            same_domain_only=bool(same_domain),
        )

        return result
