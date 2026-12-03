"""Idempotent upgrade of legacy sig_* tables to composite (signal_key, version) PK."""

from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.engine import Engine

from data_concierge_app.signal_store.connection import get_signal_store_engine
from data_concierge_app.signal_store.ddl import TABLE_NAME_PATTERN, validate_table_name

logger = logging.getLogger(__name__)


def _table_has_version_pk(conn, table_name: str) -> bool:
    row = conn.execute(
        text(
            """
SELECT 1
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
  ON tc.constraint_name = kcu.constraint_name
  AND tc.table_schema = kcu.table_schema
WHERE tc.table_schema = 'public'
  AND tc.table_name = :table_name
  AND tc.constraint_type = 'PRIMARY KEY'
  AND kcu.column_name = 'version'
LIMIT 1
"""
        ),
        {"table_name": table_name},
    ).first()
    return row is not None


def upgrade_entity_table_version_column(table_name: str, engine: Engine | None = None) -> bool:
    """Upgrade one signal table. Returns True if migration ran, False if already upgraded."""
    validate_table_name(table_name)
    eng = engine or get_signal_store_engine()

    with eng.begin() as conn:
        exists = conn.execute(
            text(
                """
SELECT 1 FROM information_schema.tables
WHERE table_schema = 'public' AND table_name = :table_name
"""
            ),
            {"table_name": table_name},
        ).first()
        if exists is None:
            return False

        if _table_has_version_pk(conn, table_name):
            return False

        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS version TEXT NOT NULL DEFAULT '0.0.0'"))
        conn.execute(text(f"ALTER TABLE {table_name} DROP CONSTRAINT IF EXISTS {table_name}_pkey"))
        conn.execute(text(f"ALTER TABLE {table_name} ADD PRIMARY KEY (signal_key, version)"))

    logger.info("Upgraded signal table %s to versioned primary key", table_name)
    return True


def upgrade_all_signal_tables(engine: Engine | None = None) -> int:
    """Upgrade every sig_* table in the signal-store database. Returns count migrated."""
    eng = engine or get_signal_store_engine()
    migrated = 0
    with eng.connect() as conn:
        rows = conn.execute(
            text(
                """
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name LIKE 'sig\\_%' ESCAPE '\\'
ORDER BY table_name
"""
            )
        ).fetchall()

    for (table_name,) in rows:
        if not TABLE_NAME_PATTERN.match(table_name):
            continue
        if upgrade_entity_table_version_column(table_name, eng):
            migrated += 1
    return migrated
