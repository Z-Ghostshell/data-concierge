from __future__ import annotations

import pytest

from data_concierge_app.config_resolver import get_effective_settings
from data_concierge_app.node_env_context import (
    get_active_profile_vars,
    node_env_scope,
    resolve_node_env_name,
)
from data_concierge_app.schemas.pipeline import NodeDefinition, PipelineDefinition
from data_concierge_app.settings import get_settings


def test_resolve_inherits_default_node_env() -> None:
    pipeline = PipelineDefinition(
        name="p",
        default_node_env="pipeline-default",
        nodes=[NodeDefinition(id="n1", type="t")],
    )
    assert resolve_node_env_name(pipeline.nodes[0], pipeline) == "pipeline-default"


def test_resolve_node_override_wins() -> None:
    pipeline = PipelineDefinition(
        name="p",
        default_node_env="pipeline-default",
        nodes=[NodeDefinition(id="n1", type="t", node_env="node-override")],
    )
    assert resolve_node_env_name(pipeline.nodes[0], pipeline) == "node-override"


def test_unknown_profile_does_not_raise(db, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARALLEL_API_KEY", "fallback")
    get_settings.cache_clear()
    pipeline = PipelineDefinition(
        name="p",
        default_node_env="missing-profile",
        nodes=[NodeDefinition(id="n1", type="t")],
    )
    name = resolve_node_env_name(pipeline.nodes[0], pipeline)
    assert name == "missing-profile"
    with node_env_scope(name, db):
        assert get_active_profile_vars() is None
        assert get_effective_settings().PARALLEL_API_KEY == "fallback"
