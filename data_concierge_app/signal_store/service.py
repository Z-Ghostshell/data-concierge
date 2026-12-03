"""Orchestration: create catalog entity and physical signal table."""

from __future__ import annotations

from sqlalchemy.orm import Session

from data_concierge_app.database.models.signal_entity import SignalEntity
from data_concierge_app.signal_store import catalog
from data_concierge_app.signal_store.ddl import ensure_entity_table
from data_concierge_app.signal_store.migrate_version_column import upgrade_entity_table_version_column
from data_concierge_app.signal_store.version_service import seed_initial_version


def create_signal_entity(
    db: Session,
    *,
    slug: str,
    display_name: str,
    entity_type: str,
    backend_id: str = catalog.DEFAULT_BACKEND_ID,
    key_hint: str | None = None,
    payload_schema: dict | None = None,
) -> SignalEntity:
    row = catalog.create_entity(
        db,
        slug=slug,
        display_name=display_name,
        entity_type=entity_type,
        backend_id=backend_id,
        key_hint=key_hint,
        payload_schema=payload_schema,
    )
    try:
        ensure_entity_table(row.table_name)
        upgrade_entity_table_version_column(row.table_name)
        seed_initial_version(db, row.id)
    except Exception:
        db.rollback()
        raise
    db.commit()
    db.refresh(row)
    return row
