"""Data Concierge node_env profiles: DB loader + env_context scopes."""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

from data_concierge_app._vendor.env_context import env_overlay_scope, environ_scope, get_active_name, get_active_vars, normalize_env_name
from data_concierge_app.config_keys import CONFIG_KEYS
from data_concierge_app.crud import node_env as node_env_crud
from data_concierge_app.schemas.pipeline import NodeDefinition, PipelineDefinition

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def _llm_router_targets(vars_map: dict[str, str]) -> dict[str, str]:
    """Prefer explicit LLM router profile keys; fall back to legacy OPENAI_* aliases."""
    base = vars_map.get("LLM_ROUTER_BASE_URL", "").strip() or vars_map.get("OPENAI_BASE_URL", "").strip()
    api_key = vars_map.get("LLM_ROUTER_API_KEY", "").strip() or vars_map.get("OPENAI_API_KEY", "").strip()
    targets: dict[str, str] = {}
    if base:
        targets["LLM_ROUTER_BASE_URL"] = base
    if api_key:
        targets["LLM_ROUTER_API_KEY"] = api_key
    return targets


# Backwards-compatible aliases for data-concierge call sites
get_active_profile_name = get_active_name
get_active_profile_vars = get_active_vars


def resolve_node_env_name(
    node_def: NodeDefinition,
    pipeline_def: PipelineDefinition,
    *,
    run_node_env: str | None = None,
) -> str | None:
    raw = node_def.node_env or run_node_env or pipeline_def.default_node_env
    return normalize_env_name(raw)


def _load_profile_vars(name: str, db: Session) -> dict[str, str] | None:
    profile = node_env_crud.get_by_name_with_variables(db, name)
    if profile is None:
        logger.debug("node_env profile %r not found; skipping", name)
        return None
    vars_map = {v.key: v.value for v in profile.variables if v.value.strip()}
    if not vars_map:
        logger.debug("node_env profile %r has no non-empty variables; skipping", name)
        return None
    return vars_map


def reset_llm_client() -> None:
    try:
        import data_concierge_app._vendor.llm_router_client.chat as chat

        chat._client = None  # noqa: SLF001
    except ImportError:
        pass


@contextmanager
def llm_env_scope(vars_map: dict[str, str] | None) -> Generator[None, None, None]:
    """Apply profile LLM router credentials to os.environ for one LLM call."""
    if not vars_map:
        yield
        return
    targets = _llm_router_targets(vars_map)
    if not targets:
        yield
        return
    with environ_scope(
        targets,
        on_apply=lambda _filtered: reset_llm_client(),
        on_restore=reset_llm_client,
    ):
        yield


@contextmanager
def node_env_scope(name: str | None, db: Session) -> Generator[None, None, None]:
    profile_name = normalize_env_name(name)
    if not profile_name:
        yield
        return

    vars_map = _load_profile_vars(profile_name, db)
    if not vars_map:
        yield
        return

    allowlisted = {k: v for k, v in vars_map.items() if k in CONFIG_KEYS and v.strip()}
    if not allowlisted:
        yield
        return

    with env_overlay_scope(allowlisted, name=profile_name):
        yield
