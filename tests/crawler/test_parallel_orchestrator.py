from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from data_concierge_app.crawler.parallel_orchestrator import run_parallel_site_crawl

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
EXAMPLE_COMPANY_SPEC = FIXTURES / "crawler_specs" / "example_company_overview.yaml"


@pytest.mark.asyncio
async def test_run_parallel_site_crawl_mocked(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(tmp_path))
    monkeypatch.setenv("PARALLEL_API_KEY", "test-key")
    from data_concierge_app.settings import get_settings

    get_settings.cache_clear()

    fake_result = {
        "output": {
            "type": "text",
            "content": "# Overview\n\nTest company.",
            "basis": [],
        },
        "run": {
            "run_id": "trun_test",
            "status": "completed",
            "processor": "core-fast",
        },
    }

    with patch(
        "data_concierge_app.crawler.parallel_orchestrator.run_parallel_task",
        return_value=fake_result,
    ):
        result = await run_parallel_site_crawl(
            pipeline_id="p1",
            run_id="run1",
            pipeline_name="parallel_storage_site_crawler",
            crawl_edges=["https://example.com/"],
            extraction_spec_path=str(EXAMPLE_COMPANY_SPEC),
            max_parallel=1,
        )

    assert result["parallel_task_count"] == 1
    assert result["entity_count"] >= 1
    assert Path(result["manifest_path"]).exists()
