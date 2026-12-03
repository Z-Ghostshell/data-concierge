"""Runtime DDL for per-entity signal tables on the signal-store Postgres."""

from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.engine import Engine

from data_concierge_app.signal_store.connection import get_signal_store_engine

TABLE_NAME_PATTERN = re.compile(r"^sig_[a-z][a-z0-9_]{0,62}$")


def validate_table_name(table_name: str) -> str:
    if not TABLE_NAME_PATTERN.match(table_name):
        raise ValueError(f"invalid signal table name: {table_name!r}")
    return table_name


def create_entity_table_sql(table_name: str) -> str:
    validate_table_name(table_name)
    return f"""
CREATE TABLE IF NOT EXISTS {table_name} (
  signal_key TEXT NOT NULL,
  version TEXT NOT NULL DEFAULT '0.0.0',
  payload JSONB NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  source_run_id UUID NULL,
  PRIMARY KEY (signal_key, version)
)
"""


def ensure_entity_table(table_name: str, engine: Engine | None = None) -> None:
    validate_table_name(table_name)
    eng = engine or get_signal_store_engine()
    with eng.begin() as conn:
        conn.execute(text(create_entity_table_sql(table_name)))
