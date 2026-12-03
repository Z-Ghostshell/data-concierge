"""Source node: sample payloads from a signal entity table."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.database.connection import get_db_session
from data_concierge_app.engine.context import RunContext
from data_concierge_app.feature_analyze.service import clamp_sample_size, sample_signal_payloads
from data_concierge_app.nodes.base import BaseNode
from data_concierge_app.signal_store import catalog

logger = logging.getLogger(__name__)


class SignalSampleNode(BaseNode):
    node_type = "source.signal_sample"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        slug = _str_param(self.params.get("signal_slug") or ctx.params.get("signal_slug"))
        if not slug:
            raise ValueError("source.signal_sample requires signal_slug param or ctx.signal_slug")

        sample_size = clamp_sample_size(_int_param(self.params.get("sample_size") or ctx.params.get("sample_size")))
        key_prefix = _str_param(self.params.get("key_prefix") or ctx.params.get("key_prefix"))

        with get_db_session() as db:
            payloads, entity_id = sample_signal_payloads(
                db,
                slug,
                sample_size=sample_size,
                key_prefix=key_prefix,
            )
            entity = catalog.get_entity_by_slug(db, slug, active_only=True)
            payload_schema = entity.payload_schema if entity else None

        logger.info("Sampled %d payloads from signal entity %s", len(payloads), slug)
        return {
            "payloads": payloads,
            "signal_slug": slug,
            "signal_entity_id": entity_id,
            "sample_size": sample_size,
            "key_prefix": key_prefix,
            "payload_schema": payload_schema,
        }


def _str_param(value: Any) -> str | None:
    if value is None or value == "":
        return None
    return str(value).strip() or None


def _int_param(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
