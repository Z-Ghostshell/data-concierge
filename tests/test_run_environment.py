from __future__ import annotations

from unittest.mock import MagicMock

from data_concierge_app.crud import node_env as node_env_crud
from data_concierge_app.run_environment import build_run_environment


def test_build_run_environment_shows_llm_gaps(db, monkeypatch) -> None:
    for key in (
        "LLM_ROUTER_BASE_URL",
        "LLM_ROUTER_API_KEY",
        "OPENAI_BASE_URL",
        "OPENAI_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)

    node_env_crud.create(db, name="default")

    pipeline = MagicMock()
    pipeline.name = "llm_based_site_crawler"
    pipeline.description = None
    pipeline.schedule_cron = None
    pipeline.definition = {
        "name": "llm_based_site_crawler",
        "default_node_env": "default",
        "nodes": [
            {
                "id": "guided_crawl",
                "type": "crawler.guided_extract",
                "params": {},
            }
        ],
        "edges": [],
    }

    ne = MagicMock()
    ne.node_id = "guided_crawl"
    ne.node_type = "crawler.guided_extract"
    ne.status = "failed"

    run = MagicMock()
    run.pipeline = pipeline
    run.pipeline_id = "pipe-1"
    run.node_env = None
    run.node_executions = [ne]

    result = build_run_environment(run, db)
    assert result.default_node_env == "default"
    node = result.nodes[0]
    assert node.profile_name == "default"
    assert node.profile_exists is True
    assert node.llm_router_ready is False
    assert any("LLM_ROUTER_BASE_URL" in w for w in node.warnings)

    node_env_crud.bulk_upsert_variables(
        db,
        node_env_crud.get_by_name(db, "default").id,
        [
            ("LLM_ROUTER_BASE_URL", "https://router.example"),
            ("LLM_ROUTER_API_KEY", "secret"),
        ],
    )
    result2 = build_run_environment(run, db)
    assert result2.nodes[0].llm_router_ready is True
    assert result2.nodes[0].warnings == []
