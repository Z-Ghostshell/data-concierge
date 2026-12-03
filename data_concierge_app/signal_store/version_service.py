"""Catalog-backed signal data version management."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session, object_session

from data_concierge_app.database.models.signal_entity import SignalEntity
from data_concierge_app.database.models.signal_entity_version import SignalEntityVersion
from data_concierge_app.signal_store import catalog
from data_concierge_app.signal_store import repository as signal_repo
from data_concierge_app.signal_store.connection import get_signal_store_session
from data_concierge_app.signal_store.versioning import DEFAULT_SIGNAL_VERSION, bump_patch, validate_version


@dataclass
class SignalVersionInfo:
    version: str
    row_count: int
    created_at: datetime
    is_active_read: bool
    is_active_write: bool
    annotation: str | None


def resolve_read_version(entity: SignalEntity, explicit: str | None = None, *, db: Session | None = None) -> str:
    if explicit is not None and explicit.strip():
        version = validate_version(explicit)
        _require_registered_version(entity, version, db=db)
        return version
    stored = entity.active_read_version or DEFAULT_SIGNAL_VERSION
    return validate_version(stored)


def resolve_write_version(entity: SignalEntity, explicit: str | None = None, *, db: Session | None = None) -> str:
    if explicit is not None and explicit.strip():
        version = validate_version(explicit)
        _require_registered_version(entity, version, db=db)
        return version
    stored = entity.active_write_version or DEFAULT_SIGNAL_VERSION
    return validate_version(stored)


def list_registered_versions(db: Session, entity_id: str) -> list[SignalEntityVersion]:
    return db.query(SignalEntityVersion).filter(SignalEntityVersion.entity_id == entity_id).order_by(SignalEntityVersion.version).all()


def seed_initial_version(db: Session, entity_id: str) -> None:
    existing = (
        db.query(SignalEntityVersion)
        .filter(
            SignalEntityVersion.entity_id == entity_id,
            SignalEntityVersion.version == DEFAULT_SIGNAL_VERSION,
        )
        .first()
    )
    if existing is None:
        db.add(SignalEntityVersion(entity_id=entity_id, version=DEFAULT_SIGNAL_VERSION))
        db.flush()


def _entity_pk(entity: SignalEntity) -> str:
    insp = sa_inspect(entity)
    if insp.identity is not None:
        return str(insp.identity[0])
    cached = entity.__dict__.get("id")
    if cached is not None:
        return str(cached)
    raise ValueError("cannot resolve signal entity id")


def _entity_slug(entity: SignalEntity) -> str:
    cached = entity.__dict__.get("slug")
    if cached is not None:
        return str(cached)
    return str(entity.slug)


def _require_registered_version(entity: SignalEntity, version: str, *, db: Session | None = None) -> None:
    session = db if db is not None else object_session(entity)
    if session is None:
        slug = entity.__dict__.get("slug")
        slug_label = repr(str(slug)) if slug is not None else "unknown"
        raise ValueError(f"version {version!r} cannot be validated for entity {slug_label} because the catalog row is detached; pass db=")
    registered = {row.version for row in list_registered_versions(session, _entity_pk(entity))}
    if version not in registered:
        raise ValueError(f"version {version!r} is not registered for entity {_entity_slug(entity)!r}")


def _require_entity(db: Session, slug: str) -> SignalEntity:
    entity = catalog.get_entity_by_slug(db, slug, active_only=True)
    if entity is None:
        raise ValueError(f"signal entity {slug!r} not found")
    return entity


def list_versions_with_counts(db: Session, slug: str) -> list[SignalVersionInfo]:
    entity = _require_entity(db, slug)
    counts: dict[str, int] = {}
    with get_signal_store_session() as signal_db:
        counts = signal_repo.count_rows_by_version(signal_db, entity.table_name)

    out: list[SignalVersionInfo] = []
    for row in list_registered_versions(db, entity.id):
        out.append(
            SignalVersionInfo(
                version=row.version,
                row_count=counts.get(row.version, 0),
                created_at=row.created_at,
                is_active_read=row.version == entity.active_read_version,
                is_active_write=row.version == entity.active_write_version,
                annotation=row.annotation,
            )
        )
    return out


def create_empty_version(db: Session, slug: str) -> SignalEntityVersion:
    entity = _require_entity(db, slug)
    version = validate_version(entity.next_version)
    if any(row.version == version for row in entity.versions):
        raise ValueError(f"version {version!r} already exists")

    row = SignalEntityVersion(entity_id=entity.id, version=version)
    db.add(row)
    entity.next_version = bump_patch(version)
    db.flush()
    return row


def set_active_versions(
    db: Session,
    slug: str,
    *,
    active_read_version: str | None = None,
    active_write_version: str | None = None,
) -> SignalEntity:
    entity = _require_entity(db, slug)
    if active_read_version is not None:
        version = validate_version(active_read_version)
        _require_registered_version(entity, version)
        entity.active_read_version = version
    if active_write_version is not None:
        version = validate_version(active_write_version)
        _require_registered_version(entity, version)
        entity.active_write_version = version
    db.flush()
    return entity


def set_next_version(db: Session, slug: str, next_version: str) -> SignalEntity:
    entity = _require_entity(db, slug)
    entity.next_version = validate_version(next_version)
    db.flush()
    return entity


def delete_version(db: Session, slug: str, version: str) -> None:
    entity = _require_entity(db, slug)
    version = validate_version(version)
    if version == entity.active_read_version:
        raise ValueError("cannot delete active read version")
    if version == entity.active_write_version:
        raise ValueError("cannot delete active write version")
    registered = list_registered_versions(db, entity.id)
    if len(registered) <= 1:
        raise ValueError("cannot delete the only remaining version")

    row = next((r for r in registered if r.version == version), None)
    if row is None:
        raise ValueError(f"version {version!r} not found")

    with get_signal_store_session() as signal_db:
        signal_repo.delete_version_rows(signal_db, entity.table_name, version)
    db.delete(row)
    db.flush()


def replicate_version(
    db: Session,
    slug: str,
    *,
    source_version: str,
    target_version: str,
    confirm_non_empty_target: bool = False,
) -> int:
    entity = _require_entity(db, slug)
    source = validate_version(source_version)
    target = validate_version(target_version)
    if source == target:
        raise ValueError("source and target version must differ")

    _require_registered_version(entity, source)
    _require_registered_version(entity, target)

    with get_signal_store_session() as signal_db:
        target_count = signal_repo.count_rows(signal_db, entity.table_name, version=target)
        if target_count > 0 and not confirm_non_empty_target:
            raise ValueError(f"target version {target!r} is not empty")
        return signal_repo.replicate_version(
            signal_db,
            entity.table_name,
            source_version=source,
            target_version=target,
        )


def available_version_tags(entity: SignalEntity) -> list[str]:
    return sorted(row.version for row in entity.versions)


def set_version_annotation(
    db: Session,
    slug: str,
    version: str,
    annotation: str | None,
) -> SignalEntityVersion:
    entity = _require_entity(db, slug)
    version = validate_version(version)
    row = next((r for r in list_registered_versions(db, entity.id) if r.version == version), None)
    if row is None:
        raise ValueError(f"version {version!r} not found")
    if annotation is None or not annotation.strip():
        row.annotation = None
    else:
        row.annotation = annotation.strip()
    db.flush()
    return row
