"""Sink node: upsert records into a Postgres table (silver layer)."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class PostgresUpsertNode(BaseNode):
    node_type = "sink.postgres_upsert"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        table = self.params.get("table", "")
        conflict_columns = self.params.get("conflict_columns", [])
        if not table:
            raise ValueError("postgres_upsert requires 'table' param")

        records = inputs.get("records", [])
        if not records:
            logger.info("No records to upsert for table %s", table)
            return {"row_count": 0, "table": table}

        from sqlalchemy import text

        from data_concierge_app.database.connection import get_db_session

        with get_db_session() as db:
            columns = list(records[0].keys())
            col_list = ", ".join(columns)
            val_placeholders = ", ".join(f":{c}" for c in columns)

            if conflict_columns:
                conflict_cols = ", ".join(conflict_columns)
                update_cols = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c not in conflict_columns)
                sql = f"INSERT INTO {table} ({col_list}) VALUES ({val_placeholders}) ON CONFLICT ({conflict_cols}) DO UPDATE SET {update_cols}"
            else:
                sql = f"INSERT INTO {table} ({col_list}) VALUES ({val_placeholders}) ON CONFLICT DO NOTHING"

            for record in records:
                db.execute(text(sql), record)

            db.commit()

        logger.info("Upserted %d records into %s", len(records), table)
        return {"row_count": len(records), "table": table}
