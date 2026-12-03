"""Catalog CRUD for signal backends and entities (app Postgres)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_concierge_app.database.models.signal_backend import SignalBackend
from data_concierge_app.database.models.signal_entity import SignalEntity
from data_concierge_app.signal_store.naming import WRITABLE_ENTITY_TYPES, table_name_for_slug, validate_slug

DEFAULT_BACKEND_ID = "default"


def list_backends(db: Session) -> list[SignalBackend]:
    return db.query(SignalBackend).order_by(SignalBackend.id).all()


def get_backend(db: Session, backend_id: str) -> SignalBackend | None:
    return db.query(SignalBackend).filter(SignalBackend.id == backend_id).first()


def list_entities(db: Session, *, include_deleted: bool = False) -> list[SignalEntity]:
    q = db.query(SignalEntity)
    if not include_deleted:
        q = q.filter(SignalEntity.deleted_at.is_(None))
    return q.order_by(SignalEntity.slug).all()


def get_entity_by_slug(db: Session, slug: str, *, active_only: bool = True) -> SignalEntity | None:
    q = db.query(SignalEntity).filter(SignalEntity.slug == slug)
    if active_only:
        q = q.filter(SignalEntity.deleted_at.is_(None))
    return q.first()


def _entity_values(
    *,
    slug: str,
    display_name: str,
    entity_type: str,
    backend_id: str,
    key_hint: str | None,
    payload_schema: dict | None,
) -> dict[str, Any]:
    normalized_slug = validate_slug(slug)
    et = entity_type.strip().lower()
    return {
        "id": str(uuid.uuid4()),
        "slug": normalized_slug,
        "display_name": display_name.strip(),
        "entity_type": et,
        "backend_id": backend_id,
        "table_name": table_name_for_slug(normalized_slug),
        "key_hint": key_hint.strip() if key_hint else None,
        "payload_schema": payload_schema,
        "deleted_at": None,
    }


def _apply_entity_field_updates(
    row: SignalEntity,
    *,
    display_name: str,
    key_hint: str | None,
    payload_schema: dict | None,
) -> None:
    row.display_name = display_name.strip()
    row.key_hint = key_hint.strip() if key_hint else None
    row.payload_schema = payload_schema
    row.deleted_at = None


def _upsert_entity_on_slug_conflict(db: Session, values: dict[str, Any]) -> SignalEntity:
    """Revive or update a slug reserved by an invisible/deleted catalog row."""
    dialect = db.get_bind().dialect.name
    update_fields = {
        "display_name": values["display_name"],
        "key_hint": values["key_hint"],
        "payload_schema": values["payload_schema"],
        "deleted_at": None,
    }
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as dialect_insert
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as dialect_insert
    else:
        raise RuntimeError(f"signal entity slug upsert is not supported for dialect {dialect!r}")

    stmt = (
        dialect_insert(SignalEntity)
        .values(**values)
        .on_conflict_do_update(index_elements=[SignalEntity.slug], set_=update_fields)
        .returning(SignalEntity)
    )
    row = db.scalars(stmt).one()
    db.flush()
    return row


def upsert_entity_for_injection(
    db: Session,
    *,
    slug: str,
    display_name: str,
    entity_type: str,
    backend_id: str = DEFAULT_BACKEND_ID,
    key_hint: str | None = None,
    payload_schema: dict | None = None,
) -> tuple[SignalEntity, bool, bool]:
    """Register or refresh a catalog entity for pipeline injection.

    Returns ``(entity, created, revived)``. ``revived`` is True when an
    invisible/deleted slug conflict was reconciled via upsert.
    """
    normalized_slug = validate_slug(slug)
    et = entity_type.strip().lower()
    if et not in WRITABLE_ENTITY_TYPES:
        raise ValueError(f"entity_type {entity_type!r} is not writable in v1 (supported: {sorted(WRITABLE_ENTITY_TYPES)})")

    backend = get_backend(db, backend_id)
    if backend is None:
        raise ValueError(f"signal backend {backend_id!r} not found")

    existing = get_entity_by_slug(db, normalized_slug, active_only=False)
    if existing is not None:
        _apply_entity_field_updates(
            existing,
            display_name=display_name,
            key_hint=key_hint,
            payload_schema=payload_schema,
        )
        db.flush()
        return existing, False, False

    values = _entity_values(
        slug=normalized_slug,
        display_name=display_name,
        entity_type=et,
        backend_id=backend_id,
        key_hint=key_hint,
        payload_schema=payload_schema,
    )
    try:
        row = SignalEntity(**values)
        db.add(row)
        db.flush()
        return row, True, False
    except IntegrityError:
        db.rollback()
        row = _upsert_entity_on_slug_conflict(db, values)
        return row, False, True


def create_entity(
    db: Session,
    *,
    slug: str,
    display_name: str,
    entity_type: str,
    backend_id: str = DEFAULT_BACKEND_ID,
    key_hint: str | None = None,
    payload_schema: dict | None = None,
) -> SignalEntity:
    normalized_slug = validate_slug(slug)
    et = entity_type.strip().lower()
    if et not in WRITABLE_ENTITY_TYPES:
        raise ValueError(f"entity_type {entity_type!r} is not writable in v1 (supported: {sorted(WRITABLE_ENTITY_TYPES)})")

    backend = get_backend(db, backend_id)
    if backend is None:
        raise ValueError(f"signal backend {backend_id!r} not found")

    if get_entity_by_slug(db, normalized_slug, active_only=False):
        raise ValueError(f"signal entity slug {normalized_slug!r} already exists")

    row = SignalEntity(
        id=str(uuid.uuid4()),
        slug=normalized_slug,
        display_name=display_name.strip(),
        entity_type=et,
        backend_id=backend_id,
        table_name=table_name_for_slug(normalized_slug),
        key_hint=key_hint.strip() if key_hint else None,
        payload_schema=payload_schema,
    )
    db.add(row)
    db.flush()
    return row


def update_entity_metadata(
    db: Session,
    slug: str,
    *,
    display_name: str | None = None,
    key_hint: str | None = None,
    payload_schema: dict | None = None,
    viewer_inspector_id: str | None = None,
    geo_analyzer_config: dict | None = None,
    clear_geo_analyzer_config: bool = False,
    time_series_analyzer_config: dict | None = None,
    clear_time_series_analyzer_config: bool = False,
) -> SignalEntity | None:
    row = get_entity_by_slug(db, slug, active_only=True)
    if row is None:
        return None
    if display_name is not None:
        row.display_name = display_name.strip()
    if key_hint is not None:
        row.key_hint = key_hint.strip() if key_hint else None
    if payload_schema is not None:
        row.payload_schema = payload_schema
    if viewer_inspector_id is not None:
        row.viewer_inspector_id = viewer_inspector_id.strip() if viewer_inspector_id else None
    if clear_geo_analyzer_config:
        row.geo_analyzer_config = None
    elif geo_analyzer_config is not None:
        row.geo_analyzer_config = geo_analyzer_config
    if clear_time_series_analyzer_config:
        row.time_series_analyzer_config = None
    elif time_series_analyzer_config is not None:
        row.time_series_analyzer_config = time_series_analyzer_config
    db.flush()
    return row


def set_geo_analyzer_config(db: Session, slug: str, config: dict | None) -> SignalEntity | None:
    row = get_entity_by_slug(db, slug, active_only=True)
    if row is None:
        return None
    row.geo_analyzer_config = config
    db.flush()
    return row


def set_time_series_analyzer_config(db: Session, slug: str, config: dict | None) -> SignalEntity | None:
    row = get_entity_by_slug(db, slug, active_only=True)
    if row is None:
        return None
    row.time_series_analyzer_config = config
    db.flush()
    return row


def set_viewer_inspector(db: Session, slug: str, inspector_id: str | None) -> SignalEntity | None:
    row = get_entity_by_slug(db, slug, active_only=True)
    if row is None:
        return None
    row.viewer_inspector_id = inspector_id
    db.flush()
    return row


def soft_delete_entity(db: Session, slug: str) -> SignalEntity | None:
    row = get_entity_by_slug(db, slug, active_only=True)
    if row is None:
        return None
    row.deleted_at = datetime.now(UTC)
    db.flush()
    return row
