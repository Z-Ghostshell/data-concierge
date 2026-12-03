"""Sink node: upsert records into a signal entity table (signal-store Postgres)."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.database.connection import get_db_session
from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode
from data_concierge_app.signal_store import catalog
from data_concierge_app.signal_store import repository as signal_repo
from data_concierge_app.signal_store.connection import get_signal_store_session
from data_concierge_app.signal_store.version_service import resolve_write_version

logger = logging.getLogger(__name__)


class SignalUpsertNode(BaseNode):
    node_type = "sink.signal_upsert"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        entity_slug = self.params.get("signal_entity", "")
        if not entity_slug:
            raise ValueError("signal_upsert requires 'signal_entity' param")

        key_field = self.params.get("key_field", "source_id")
        key_prefix = self.params.get("key_prefix", "") or ""
        fixed_signal_key = self.params.get("signal_key")
        payload_input = self.params.get("payload_input", "output")

        if fixed_signal_key:
            payload = inputs.get(payload_input)
            if payload is None:
                logger.info(
                    "No %s payload to upsert for signal entity %s",
                    payload_input,
                    entity_slug,
                )
                return {"row_count": 0, "signal_entity": entity_slug}
            records = [{"signal_key": str(fixed_signal_key), "payload": payload}]
        else:
            records = inputs.get("records", [])

        if not records:
            logger.info("No records to upsert for signal entity %s", entity_slug)
            return {"row_count": 0, "signal_entity": entity_slug}

        with get_db_session() as db:
            entity = catalog.get_entity_by_slug(db, entity_slug, active_only=True)
            if entity is None:
                raise ValueError(f"signal entity {entity_slug!r} not found or deleted")
            if entity.entity_type not in catalog.WRITABLE_ENTITY_TYPES:
                raise ValueError(f"signal entity {entity_slug!r} type {entity.entity_type!r} is not writable")
            table_name = entity.table_name
            explicit_write = _str_param(ctx.params.get("write_version")) or _str_param(self.params.get("write_version"))
            write_version = resolve_write_version(entity, explicit_write, db=db)

        rows: list[dict[str, Any]] = []
        for record in records:
            if not isinstance(record, dict):
                continue
            signal_key = record.get("signal_key")
            if not signal_key:
                key_val = record.get(key_field)
                if key_val is None or key_val == "":
                    logger.warning("Skipping record without signal_key or %s", key_field)
                    continue
                signal_key = f"{key_prefix}{key_val}"
            payload = record.get("payload", record)
            rows.append(
                {
                    "signal_key": str(signal_key),
                    "payload": payload,
                    "source_run_id": record.get("source_run_id") or ctx.run_id,
                }
            )

        if not rows:
            return {"row_count": 0, "signal_entity": entity_slug}

        with get_signal_store_session() as signal_db:
            count = signal_repo.upsert_rows(signal_db, table_name, rows, version=write_version)

        logger.info("Upserted %d rows into signal entity %s (%s)", count, entity_slug, table_name)
        return {"row_count": count, "signal_entity": entity_slug, "table_name": table_name, "write_version": write_version}


def _str_param(value: object) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() in {"none", "null"}:
        return None
    return s
