"""Parallel Task API site extraction orchestration."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from data_concierge_app.config_resolver import get_effective_settings
from data_concierge_app.crawler.models import CrawlManifest, ParallelTaskRecord
from data_concierge_app.crawler.parallel_client import run_parallel_task
from data_concierge_app.crawler.parallel_task import (
    entities_from_run_result,
    serialize_run_result,
    url_storage_key,
)
from data_concierge_app.crawler.spec import load_extraction_spec
from data_concierge_app.crawler.storage import CrawlStorage

logger = logging.getLogger(__name__)


async def _run_one_url(
    url: str,
    spec: Any,
    storage: CrawlStorage,
    *,
    processor: str | None,
    api_timeout: float | None,
    semaphore: asyncio.Semaphore,
) -> tuple[ParallelTaskRecord, list[str]]:
    async with semaphore:
        try:
            run_result = await asyncio.to_thread(
                run_parallel_task,
                url,
                spec,
                processor=processor,
                api_timeout=api_timeout,
            )
        except Exception as e:
            logger.error("Parallel task failed for %s: %s", url, e)
            key = url_storage_key(url)
            err_path = storage.write_task_run(
                key,
                {"seed_url": url, "error": str(e)},
            )
            return (
                ParallelTaskRecord(
                    seed_url=url,
                    parallel_run_id="",
                    status="failed",
                    processor=processor or get_effective_settings().PARALLEL_PROCESSOR,
                    result_path=err_path,
                ),
                [],
            )

    serialized = serialize_run_result(run_result)
    run_meta = serialized.get("run") or {}
    parallel_run_id = str(run_meta.get("run_id") or "")
    status = str(run_meta.get("status") or "completed")
    output = serialized.get("output") or {}
    output_type = str(output.get("type") or "text")

    key = url_storage_key(url)
    result_path = storage.write_task_run(key, {"seed_url": url, **serialized})

    entity_paths: list[str] = []
    for entity in entities_from_run_result(url, spec, run_result):
        path = storage.write_entity(entity)
        storage.append_entities_jsonl(entity)
        entity_paths.append(path)

    task_record = ParallelTaskRecord(
        seed_url=url,
        parallel_run_id=parallel_run_id,
        status=status,
        processor=str(run_meta.get("processor") or processor or get_effective_settings().PARALLEL_PROCESSOR),
        result_path=result_path,
        output_type=output_type,
    )
    return task_record, entity_paths


async def run_parallel_site_crawl(
    *,
    pipeline_id: str,
    run_id: str,
    pipeline_name: str,
    crawl_edges: list[str],
    extraction_spec_path: str,
    processor: str | None = None,
    max_parallel: int | None = None,
    api_timeout: float | None = None,
) -> dict[str, Any]:
    settings = get_effective_settings()
    spec = load_extraction_spec(extraction_spec_path)
    storage = CrawlStorage(pipeline_id, run_id, storage_key="parallel")
    max_parallel = max_parallel if max_parallel is not None else settings.PARALLEL_MAX_PARALLEL
    processor = processor or settings.PARALLEL_PROCESSOR

    started_at = datetime.now(UTC)
    semaphore = asyncio.Semaphore(max(1, max_parallel))

    tasks = [
        _run_one_url(
            url,
            spec,
            storage,
            processor=processor,
            api_timeout=api_timeout,
            semaphore=semaphore,
        )
        for url in crawl_edges
    ]
    results = await asyncio.gather(*tasks)

    parallel_tasks: list[ParallelTaskRecord] = []
    entity_paths: list[str] = []
    for task_record, paths in results:
        parallel_tasks.append(task_record)
        entity_paths.extend(paths)

    domains = sorted({urlparse(t.seed_url).netloc.lower() for t in parallel_tasks if t.seed_url})

    manifest = CrawlManifest(
        run_id=run_id,
        pipeline_name=pipeline_name,
        started_at=started_at,
        finished_at=datetime.now(UTC),
        crawler_backend="parallel",
        crawl_edges=crawl_edges,
        pages_visited=len(crawl_edges),
        entities_extracted=len(entity_paths),
        extraction_goal=spec.goal,
        entity_type=spec.entity_type,
        parallel_processor=processor,
        site_domains=domains,
        entity_paths=entity_paths,
        parallel_tasks=parallel_tasks,
    )
    manifest_path = storage.write_manifest(manifest)

    return {
        "crawl_root": storage.base_uri,
        "manifest_path": manifest_path,
        "entity_count": len(entity_paths),
        "asset_count": 0,
        "pages_visited": len(crawl_edges),
        "parallel_task_count": len(parallel_tasks),
    }
