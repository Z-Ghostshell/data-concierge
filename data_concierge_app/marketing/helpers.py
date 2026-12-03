"""Shared helpers for marketing output assembly."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from data_concierge_app.marketing.models.common import StrategyMetadata
from data_concierge_app.marketing.models.strategy import PipelineStrategy


def make_output_metadata(strategy: PipelineStrategy, *, type_suffix: str) -> StrategyMetadata:
    return StrategyMetadata(
        name=f"{strategy.metadata.name}-{type_suffix}",
        description=(f"{type_suffix.replace('-', ' ').capitalize()} output from {strategy.metadata.name}"),
        version=strategy.metadata.version,
        created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        type=type_suffix,
        source_strategy=strategy.metadata.name,
    )


def llm_result_to_dict(raw: Any) -> dict[str, Any]:
    if hasattr(raw, "model_dump"):
        return raw.model_dump(mode="json")
    if isinstance(raw, dict):
        return raw
    return {}
