"""Load and resolve marketing pipeline strategies from path or run context."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.models.strategy import (
    PIPELINE_EXPECTED_STRATEGY_TYPE,
    PipelineStrategy,
)

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_MONOREPO_ROOT = _PROJECT_ROOT.parent.parent


def resolve_strategy_path(path: str) -> Path:
    p = Path(path)
    if p.is_absolute() and p.exists():
        return p.resolve()
    if p.exists():
        return p.resolve()
    for root in (_PROJECT_ROOT, _MONOREPO_ROOT):
        candidate = root / path
        if candidate.exists():
            return candidate.resolve()
    return (_PROJECT_ROOT / path).resolve()


def _inline_strategy_dict(ctx: RunContext, expected_type: str) -> dict[str, Any]:
    params = ctx.params
    metadata = params.get("metadata")
    if metadata is None:
        metadata = {"name": ctx.pipeline_name, "type": expected_type}
    elif isinstance(metadata, dict) and not metadata.get("type"):
        metadata = {**metadata, "type": expected_type}

    data: dict[str, Any] = {
        "metadata": metadata,
        "sources": params.get("sources", []),
        "ai": params.get("ai"),
        "prompt_instruction": params.get("prompt_instruction"),
        "action": params.get("action"),
        "target_relevant_items": params.get("target_relevant_items"),
        "product": params.get("product"),
        "target_personas": params.get("target_personas", []),
        "focus": params.get("focus"),
        "max_communities": params.get("max_communities", 50),
        "max_actions_per_community": params.get("max_actions_per_community", 10),
        "community_batch_size": params.get("community_batch_size", 8),
    }
    return {k: v for k, v in data.items() if v is not None}


def resolve_strategy(ctx: RunContext) -> PipelineStrategy:
    expected_type = PIPELINE_EXPECTED_STRATEGY_TYPE.get(ctx.pipeline_name, "rss-analysis")
    strategy_path = ctx.params.get("strategy_path")

    if strategy_path:
        path = resolve_strategy_path(str(strategy_path))
        if not path.exists():
            raise FileNotFoundError(f"strategy file not found: {path}")
        with open(path, encoding="utf-8") as f:
            raw = yaml.safe_load(f)
        if not isinstance(raw, dict):
            raise ValueError(f"invalid strategy YAML (expected mapping): {path}")
        inline_keys = [k for k in ("sources", "prompt_instruction", "product", "target_personas") if ctx.params.get(k)]
        if inline_keys:
            logger.warning(
                "strategy_path is set; ignoring inline run context keys: %s",
                ", ".join(inline_keys),
            )
        strategy = PipelineStrategy.model_validate(raw)
    else:
        raw = _inline_strategy_dict(ctx, expected_type)
        if not raw.get("sources"):
            raise ValueError("run context requires 'sources' or 'strategy_path'")
        meta = raw.get("metadata")
        if isinstance(meta, dict):
            declared = meta.get("type")
            if declared and declared != expected_type:
                raise ValueError(f"strategy type {declared!r} does not match pipeline {ctx.pipeline_name!r} (expected {expected_type!r})")
        strategy = PipelineStrategy.model_validate(raw)

    if strategy.metadata.type != expected_type:
        raise ValueError(f"strategy type {strategy.metadata.type!r} does not match pipeline {ctx.pipeline_name!r} (expected {expected_type!r})")
    return strategy
