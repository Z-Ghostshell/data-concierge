"""Resolve effective node_env for a run (dashboard diagnostics)."""

from __future__ import annotations

import os

from sqlalchemy.orm import Session

from data_concierge_app.config_keys import CONFIG_KEY_GROUPS, CONFIG_KEYS, SECRET_KEYS
from data_concierge_app.config_resolver import mask_secret
from data_concierge_app.crud import node_env as node_env_crud
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.executor import Executor
from data_concierge_app.node_env_context import _llm_router_targets, resolve_node_env_name
from data_concierge_app.schemas.pipeline import NodeDefinition
from data_concierge_app.schemas.run_environment import (
    RunEnvironmentResponse,
    RunEnvironmentVariable,
    RunNodeEnvironment,
)

LLM_NODE_TYPES = frozenset({"crawler.guided_extract", "analyzer.json_feature"})
PARALLEL_NODE_TYPES = frozenset({"crawler.parallel_extract"})


def _keys_for_node(node_type: str) -> list[str]:
    keys: list[str] = []
    if node_type in LLM_NODE_TYPES:
        keys.extend(CONFIG_KEY_GROUPS["llm"])
        keys.extend(CONFIG_KEY_GROUPS["llm_legacy"])
    if node_type in PARALLEL_NODE_TYPES:
        keys.extend(CONFIG_KEY_GROUPS["parallel"])
    if not keys:
        keys = list(CONFIG_KEYS)
    seen: set[str] = set()
    ordered: list[str] = []
    for key in keys:
        if key not in seen:
            seen.add(key)
            ordered.append(key)
    return ordered


def _host_fallback(key: str) -> str:
    val = (os.getenv(key) or "").strip()
    if val:
        return val
    if key == "OPENAI_BASE_URL":
        return (os.getenv("LLM_ROUTER_BASE_URL") or "").strip()
    if key == "OPENAI_API_KEY":
        return (os.getenv("LLM_ROUTER_API_KEY") or "").strip()
    return ""


def _variable_view(key: str, profile_value: str) -> RunEnvironmentVariable:
    is_secret = key in SECRET_KEYS
    effective = profile_value.strip() or _host_fallback(key)
    configured = bool(effective)
    if is_secret:
        return RunEnvironmentVariable(
            key=key,
            configured=configured,
            is_secret=True,
            value=None,
            value_masked=mask_secret(effective) if configured else None,
            source="profile" if profile_value.strip() else ("host" if configured else None),
        )
    return RunEnvironmentVariable(
        key=key,
        configured=configured,
        is_secret=False,
        value=effective or None,
        value_masked=None,
        source="profile" if profile_value.strip() else ("host" if configured else None),
    )


def _warnings_for_node(
    node_type: str,
    profile_name: str | None,
    profile_exists: bool,
    vars_by_key: dict[str, str],
) -> list[str]:
    warnings: list[str] = []
    if not profile_name:
        warnings.append("No node_env profile is bound (set default_node_env on the pipeline or node_env on this node).")
        return warnings
    if not profile_exists:
        warnings.append(f'Profile "{profile_name}" does not exist. Create it under Node Environments.')
        return warnings
    if not any(v.strip() for v in vars_by_key.values()):
        warnings.append(f'Profile "{profile_name}" has no configured variables.')
    if node_type in LLM_NODE_TYPES:
        llm_targets = _llm_router_targets(vars_by_key)
        if not llm_targets.get("LLM_ROUTER_BASE_URL"):
            if not _host_fallback("LLM_ROUTER_BASE_URL"):
                warnings.append("LLM_ROUTER_BASE_URL is not set (profile or host environment).")
        if not llm_targets.get("LLM_ROUTER_API_KEY"):
            if not _host_fallback("LLM_ROUTER_API_KEY"):
                warnings.append("LLM_ROUTER_API_KEY is not set (profile or host environment).")
    return warnings


def _build_node_env(
    node_id: str,
    node_type: str,
    execution_status: str,
    node_def: NodeDefinition | None,
    definition,
    run: Run,
    db: Session,
) -> RunNodeEnvironment:
    profile_name = resolve_node_env_name(node_def, definition, run_node_env=run.node_env) if node_def else None
    profile = node_env_crud.get_by_name(db, profile_name) if profile_name else None
    vars_by_key = {v.key: v.value for v in profile.variables} if profile else {}
    keys = _keys_for_node(node_type)
    variables = [_variable_view(k, vars_by_key.get(k, "")) for k in keys]
    llm_ready = True
    if node_type in LLM_NODE_TYPES:
        combined = dict(vars_by_key)
        for key in (*CONFIG_KEY_GROUPS["llm"], *CONFIG_KEY_GROUPS["llm_legacy"]):
            if not combined.get(key, "").strip():
                combined[key] = _host_fallback(key)
        llm_ready = bool(_llm_router_targets(combined))
    return RunNodeEnvironment(
        node_id=node_id,
        node_type=node_type,
        execution_status=execution_status,
        profile_name=profile_name,
        profile_exists=profile is not None,
        variables=variables,
        llm_router_ready=llm_ready,
        warnings=_warnings_for_node(node_type, profile_name, profile is not None, vars_by_key),
    )


def build_node_step_environment(run: Run, node_id: str, db: Session) -> RunNodeEnvironment | None:
    pipeline = run.pipeline
    definition = Executor(db)._load_definition(pipeline)
    node_map = {n.id: n for n in definition.nodes}

    ne = next((n for n in run.node_executions if n.node_id == node_id), None)
    if ne is None:
        return None

    return _build_node_env(
        node_id=ne.node_id,
        node_type=ne.node_type,
        execution_status=ne.status,
        node_def=node_map.get(ne.node_id),
        definition=definition,
        run=run,
        db=db,
    )


def build_run_environment(run: Run, db: Session) -> RunEnvironmentResponse:
    pipeline = run.pipeline
    definition = Executor(db)._load_definition(pipeline)
    node_map = {n.id: n for n in definition.nodes}

    nodes_out: list[RunNodeEnvironment] = []
    for ne in sorted(run.node_executions, key=lambda x: x.node_id):
        node_def: NodeDefinition | None = node_map.get(ne.node_id)
        nodes_out.append(
            _build_node_env(
                node_id=ne.node_id,
                node_type=ne.node_type,
                execution_status=ne.status,
                node_def=node_def,
                definition=definition,
                run=run,
                db=db,
            )
        )

    return RunEnvironmentResponse(
        pipeline_id=run.pipeline_id,
        pipeline_name=pipeline.name if pipeline else None,
        default_node_env=definition.default_node_env,
        run_node_env=run.node_env,
        nodes=nodes_out,
    )
