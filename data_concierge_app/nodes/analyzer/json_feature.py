"""JSON feature analyzer node (smokelight analyzer family v1)."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.database.connection import get_db_session
from data_concierge_app.engine.context import RunContext
from data_concierge_app.feature_analyze.service import resolve_or_create_plan
from data_concierge_app.feature_analyze.stats import compute_statistics
from data_concierge_app.feature_analyze.validate_samples import validate_plan_against_samples
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class JsonFeatureAnalyzerNode(BaseNode):
    node_type = "analyzer.json_feature"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        payloads = inputs.get("payloads", [])
        signal_slug = inputs.get("signal_slug") or ctx.params.get("signal_slug")
        entity_id = inputs.get("signal_entity_id")
        payload_schema = inputs.get("payload_schema")
        key_prefix = inputs.get("key_prefix")
        sample_size = inputs.get("sample_size", len(payloads))

        if not signal_slug or not entity_id:
            raise ValueError("analyzer.json_feature requires payloads input from source.signal_sample")

        regenerate = _bool_param(self.params.get("regenerate_plan") or ctx.params.get("regenerate_plan"))
        prompt_suffix = _str_param(self.params.get("plan_prompt_suffix") or ctx.params.get("plan_prompt_suffix"))

        with get_db_session() as db:
            plan = await resolve_or_create_plan(
                db,
                entity_id=str(entity_id),
                signal_slug=str(signal_slug),
                payloads=payloads,
                payload_schema=payload_schema,
                regenerate_plan=regenerate,
                run_id=ctx.run_id,
                plan_prompt_suffix=prompt_suffix,
            )
            validate_plan_against_samples(payloads, plan)
            statistics = compute_statistics(payloads, plan)
            db.commit()

        logger.info(
            "Computed feature statistics for %s (%d features, %d samples)",
            signal_slug,
            len(plan.features),
            len(payloads),
        )
        return {
            "statistics": statistics,
            "plan_dsl": plan.to_dsl(),
            "signal_slug": signal_slug,
            "signal_entity_id": entity_id,
            "sample_size": sample_size,
            "key_prefix": key_prefix,
        }


def _bool_param(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return False
    return str(value).lower() in ("1", "true", "yes", "on")


def _str_param(value: Any) -> str | None:
    if value is None or value == "":
        return None
    return str(value).strip() or None
