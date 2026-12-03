"""Sink node: persist feature stack snapshot to app Postgres."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.database.connection import get_db_session
from data_concierge_app.engine.context import RunContext
from data_concierge_app.feature_analyze.repository import create_snapshot, get_latest_plan
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class FeatureStackSinkNode(BaseNode):
    node_type = "sink.feature_stack"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        statistics = inputs.get("statistics")
        entity_id = inputs.get("signal_entity_id")
        signal_slug = inputs.get("signal_slug")
        sample_size = inputs.get("sample_size", 0)
        key_prefix = inputs.get("key_prefix")

        if statistics is None or not entity_id:
            raise ValueError("sink.feature_stack requires statistics and signal_entity_id from analyzer")

        with get_db_session() as db:
            plan_row = get_latest_plan(db, str(entity_id))
            if plan_row is None:
                raise ValueError(f"no feature extraction plan for signal entity {signal_slug!r}")
            snap = create_snapshot(
                db,
                signal_entity_id=str(entity_id),
                plan=plan_row,
                statistics=statistics,
                sample_size=int(sample_size),
                key_prefix=str(key_prefix) if key_prefix else None,
                run_id=ctx.run_id,
            )
            db.commit()

        logger.info("Wrote feature stack snapshot %s for %s", snap.id, signal_slug)
        return {
            "snapshot_id": snap.id,
            "plan_version": plan_row.version,
            "signal_slug": signal_slug,
        }
