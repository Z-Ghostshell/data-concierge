"""Parallel Task API site extraction node."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.crawler.parallel_orchestrator import run_parallel_site_crawl
from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class ParallelExtractNode(BaseNode):
    node_type = "crawler.parallel_extract"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        crawl_edges = ctx.params.get("crawl_edges")
        if not crawl_edges:
            crawl_edges = self.params.get("crawl_edges")
        if isinstance(crawl_edges, str):
            crawl_edges = [crawl_edges]
        if not crawl_edges:
            raise ValueError("crawler.parallel_extract requires crawl_edges in run context")

        spec_path = self.params.get("extraction_spec_path") or ctx.params.get("extraction_spec_path")
        if not spec_path:
            raise ValueError("crawler.parallel_extract requires extraction_spec_path")

        processor = ctx.params.get("parallel_processor") or self.params.get("parallel_processor")
        max_parallel = ctx.params.get("max_parallel") or self.params.get("max_parallel")
        api_timeout = ctx.params.get("parallel_api_timeout") or self.params.get("parallel_api_timeout")

        if isinstance(max_parallel, str) and max_parallel.isdigit():
            max_parallel = int(max_parallel)
        if isinstance(api_timeout, str):
            try:
                api_timeout = float(api_timeout)
            except ValueError:
                api_timeout = None

        logger.info(
            "Starting Parallel site crawl: %d seeds, spec=%s, processor=%s",
            len(crawl_edges),
            spec_path,
            processor,
        )

        return await run_parallel_site_crawl(
            pipeline_id=ctx.pipeline_id,
            run_id=ctx.run_id,
            pipeline_name=ctx.pipeline_name,
            crawl_edges=list(crawl_edges),
            extraction_spec_path=str(spec_path),
            processor=str(processor) if processor else None,
            max_parallel=int(max_parallel) if max_parallel is not None else None,
            api_timeout=float(api_timeout) if api_timeout is not None else None,
        )
