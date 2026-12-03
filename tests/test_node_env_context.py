from __future__ import annotations

import asyncio

import pytest

from data_concierge_app.config_resolver import get_effective_settings
from data_concierge_app.crud import node_env as node_env_crud
from data_concierge_app.node_env_context import (
    get_active_profile_vars,
    llm_env_scope,
    node_env_scope,
    resolve_node_env_name,
)
from data_concierge_app.schemas.pipeline import NodeDefinition, PipelineDefinition
from data_concierge_app.settings import get_settings


def test_resolve_node_env_name_prefers_node_over_default() -> None:
    pipeline = PipelineDefinition(
        name="p",
        default_node_env="default-profile",
        nodes=[NodeDefinition(id="a", type="t", node_env="node-profile")],
    )
    node = pipeline.nodes[0]
    assert resolve_node_env_name(node, pipeline) == "node-profile"


def test_resolve_node_env_name_run_override() -> None:
    pipeline = PipelineDefinition(
        name="p",
        default_node_env="pipeline-default",
        nodes=[NodeDefinition(id="a", type="t")],
    )
    assert resolve_node_env_name(pipeline.nodes[0], pipeline, run_node_env="run-override") == "run-override"


def test_resolve_node_env_name_node_beats_run_override() -> None:
    pipeline = PipelineDefinition(
        name="p",
        default_node_env="pipeline-default",
        nodes=[NodeDefinition(id="a", type="t", node_env="node-override")],
    )
    assert resolve_node_env_name(pipeline.nodes[0], pipeline, run_node_env="run-override") == "node-override"


def test_resolve_node_env_name_uses_default() -> None:
    pipeline = PipelineDefinition(
        name="p",
        default_node_env="default-profile",
        nodes=[NodeDefinition(id="a", type="t")],
    )
    assert resolve_node_env_name(pipeline.nodes[0], pipeline) == "default-profile"


def test_resolve_node_env_name_blank_is_none() -> None:
    pipeline = PipelineDefinition(name="p", default_node_env="  ", nodes=[])
    assert resolve_node_env_name(NodeDefinition(id="a", type="t"), pipeline) is None


def test_node_env_scope_missing_profile_no_op(db, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARALLEL_API_KEY", "from-host")
    get_settings.cache_clear()
    with node_env_scope("does-not-exist", db):
        assert get_active_profile_vars() is None
        assert get_effective_settings().PARALLEL_API_KEY == "from-host"


def test_node_env_scope_applies_variables(db, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PARALLEL_API_KEY", raising=False)
    profile = node_env_crud.create(db, name="test-parallel")
    node_env_crud.bulk_upsert_variables(
        db,
        profile.id,
        [("PARALLEL_API_KEY", "profile-key")],
    )
    with node_env_scope("test-parallel", db):
        assert get_active_profile_vars()["PARALLEL_API_KEY"] == "profile-key"
        assert get_effective_settings().PARALLEL_API_KEY == "profile-key"
    assert get_active_profile_vars() is None


def test_node_env_scope_empty_profile_no_op(db, monkeypatch: pytest.MonkeyPatch) -> None:
    node_env_crud.create(db, name="empty-profile")
    monkeypatch.setenv("PARALLEL_API_KEY", "host")
    get_settings.cache_clear()
    with node_env_scope("empty-profile", db):
        assert get_active_profile_vars() is None
        assert get_effective_settings().PARALLEL_API_KEY == "host"


def test_llm_env_scope_sets_llm_router_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_ROUTER_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_ROUTER_API_KEY", raising=False)
    with llm_env_scope(
        {
            "LLM_ROUTER_BASE_URL": "https://llm-router.example",
            "LLM_ROUTER_API_KEY": "router-key",
        }
    ):
        import os

        assert os.environ["LLM_ROUTER_BASE_URL"] == "https://llm-router.example"
        assert os.environ["LLM_ROUTER_API_KEY"] == "router-key"
    import os

    assert "LLM_ROUTER_BASE_URL" not in os.environ
    assert "LLM_ROUTER_API_KEY" not in os.environ


def test_llm_env_scope_openai_alias_maps_to_router(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_ROUTER_BASE_URL", raising=False)
    with llm_env_scope({"OPENAI_BASE_URL": "https://legacy.example", "OPENAI_API_KEY": "legacy-key"}):
        import os

        assert os.environ["LLM_ROUTER_BASE_URL"] == "https://legacy.example"
        assert os.environ["LLM_ROUTER_API_KEY"] == "legacy-key"


@pytest.mark.asyncio
async def test_concurrent_scopes_do_not_leak(db, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PARALLEL_API_KEY", raising=False)
    a = node_env_crud.create(db, name="profile-a")
    b = node_env_crud.create(db, name="profile-b")
    node_env_crud.bulk_upsert_variables(db, a.id, [("PARALLEL_API_KEY", "key-a")])
    node_env_crud.bulk_upsert_variables(db, b.id, [("PARALLEL_API_KEY", "key-b")])

    async def read_in_scope(name: str) -> str:
        with node_env_scope(name, db):
            await asyncio.sleep(0.05)
            return get_effective_settings().PARALLEL_API_KEY

    key_a, key_b = await asyncio.gather(
        read_in_scope("profile-a"),
        read_in_scope("profile-b"),
    )
    assert key_a == "key-a"
    assert key_b == "key-b"
