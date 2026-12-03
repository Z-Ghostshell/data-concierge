"""Parallel Web Systems Task API client wrapper."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.config_resolver import get_effective_settings
from data_concierge_app.crawler.models import ExtractionSpec
from data_concierge_app.crawler.parallel_task import build_task_input, build_task_spec

logger = logging.getLogger(__name__)


def get_parallel_client():
    from parallel import Parallel

    settings = get_effective_settings()
    if not settings.PARALLEL_API_KEY:
        raise ValueError("PARALLEL_API_KEY is not set")
    return Parallel(api_key=settings.PARALLEL_API_KEY)


def run_parallel_task(
    url: str,
    spec: ExtractionSpec,
    *,
    processor: str | None = None,
    api_timeout: float | None = None,
) -> Any:
    """Create a Parallel task run and block until result is ready."""
    settings = get_effective_settings()
    client = get_parallel_client()
    proc = processor or settings.PARALLEL_PROCESSOR
    timeout = api_timeout if api_timeout is not None else settings.PARALLEL_API_TIMEOUT_SECONDS

    task_input = build_task_input(url, spec)
    task_spec = build_task_spec(spec)

    logger.info("Parallel task_run.create url=%s processor=%s", url, proc)
    task_run = client.task_run.create(
        input=task_input,
        processor=proc,
        task_spec=task_spec,
    )
    run_id = task_run.run_id
    logger.info("Parallel task_run.result run_id=%s", run_id)
    return client.task_run.result(run_id, api_timeout=timeout)
