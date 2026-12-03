from __future__ import annotations

from contextlib import contextmanager
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_concierge_app.database.models.signal_backend import SignalBackend
from data_concierge_app.database.models.signal_entity import SignalEntity
from data_concierge_app.database.models.signal_entity_version import SignalEntityVersion
from data_concierge_app.signal_store import version_service
from data_concierge_app.signal_store.versioning import bump_patch, validate_version
from tests.catalog_tables import create_signal_catalog_tables


def _session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    create_signal_catalog_tables(engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = factory()
    session.add(
        SignalBackend(
            id="default",
            kind="postgres",
            display_name="Default",
            config={},
        )
    )
    entity = SignalEntity(
        id="ent-1",
        slug="sample_entity",
        display_name="Sample",
        entity_type="document",
        backend_id="default",
        table_name="sig_sample_entity",
        active_read_version="0.0.0",
        active_write_version="0.0.0",
        next_version="0.0.1",
    )
    session.add(entity)
    session.add(SignalEntityVersion(entity_id=entity.id, version="0.0.0"))
    session.commit()
    return session


def _in_memory_signal_store():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    _create_signal_entity_table(engine, "sig_sample_entity")
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    @contextmanager
    def _session_ctx() -> Session:
        session = factory()
        try:
            yield session
        finally:
            session.close()

    return _session_ctx


def _create_signal_entity_table(engine: Engine, table_name: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                f"""
CREATE TABLE IF NOT EXISTS {table_name} (
  signal_key TEXT NOT NULL,
  version TEXT NOT NULL DEFAULT '0.0.0',
  payload TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  source_run_id TEXT NULL,
  PRIMARY KEY (signal_key, version)
)
"""
            )
        )


def test_validate_and_bump_patch() -> None:
    assert validate_version("0.0.0") == "0.0.0"
    assert validate_version("1.2.3") == "1.2.3"
    assert bump_patch("0.0.0") == "0.0.1"
    assert bump_patch("1.2.9") == "1.2.10"
    with pytest.raises(ValueError):
        validate_version("bad")


def test_create_empty_version_bumps_next() -> None:
    db = _session()
    row = version_service.create_empty_version(db, "sample_entity")
    db.commit()
    entity = db.query(SignalEntity).filter_by(slug="sample_entity").one()
    assert row.version == "0.0.1"
    assert entity.next_version == "0.0.2"
    tags = version_service.available_version_tags(entity)
    assert tags == ["0.0.0", "0.0.1"]


def test_delete_version_guards() -> None:
    db = _session()
    with pytest.raises(ValueError, match="active read"):
        version_service.delete_version(db, "sample_entity", "0.0.0")


def test_resolve_write_version_explicit_with_detached_entity() -> None:
    db = _session()
    entity = db.query(SignalEntity).filter_by(slug="sample_entity").one()
    db.commit()
    db.expunge(entity)
    assert version_service.resolve_write_version(entity, "0.0.0", db=db) == "0.0.0"


def test_resolve_write_version_explicit_detached_without_db_raises() -> None:
    db = _session()
    entity = db.query(SignalEntity).filter_by(slug="sample_entity").one()
    db.commit()
    db.expunge(entity)
    with pytest.raises(ValueError, match="detached"):
        version_service.resolve_write_version(entity, "0.0.0")


def test_set_version_annotation() -> None:
    db = _session()
    with patch(
        "data_concierge_app.signal_store.version_service.get_signal_store_session",
        _in_memory_signal_store(),
    ):
        row = version_service.set_version_annotation(db, "sample_entity", "0.0.0", "bootstrap run")
        db.commit()
        assert row.annotation == "bootstrap run"

        versions = version_service.list_versions_with_counts(db, "sample_entity")
        assert versions[0].annotation == "bootstrap run"

        version_service.set_version_annotation(db, "sample_entity", "0.0.0", None)
        db.commit()
        versions = version_service.list_versions_with_counts(db, "sample_entity")
        assert versions[0].annotation is None

        version_service.set_version_annotation(db, "sample_entity", "0.0.0", "  trimmed  ")
        db.commit()
        row = db.query(SignalEntityVersion).filter_by(entity_id="ent-1", version="0.0.0").one()
        assert row.annotation == "trimmed"


def _seed_signal_rows(session_ctx, table_name: str, version: str, keys: list[str]) -> None:
    with session_ctx() as signal_db:
        for key in keys:
            signal_db.execute(
                text(
                    f"""
INSERT INTO {table_name} (signal_key, version, payload, updated_at)
VALUES (:key, :version, :payload, CURRENT_TIMESTAMP)
"""
                ),
                {"key": key, "version": version, "payload": f'{{"k":"{key}"}}'},
            )
        signal_db.commit()


def test_replicate_version_requires_confirm_when_target_not_empty() -> None:
    db = _session()
    session_ctx = _in_memory_signal_store()
    with patch(
        "data_concierge_app.signal_store.version_service.get_signal_store_session",
        session_ctx,
    ):
        version_service.create_empty_version(db, "sample_entity")
        db.commit()
        _seed_signal_rows(session_ctx, "sig_sample_entity", "0.0.1", ["x"])

        with pytest.raises(ValueError, match="not empty"):
            version_service.replicate_version(
                db,
                "sample_entity",
                source_version="0.0.0",
                target_version="0.0.1",
            )

        with patch(
            "data_concierge_app.signal_store.version_service.signal_repo.replicate_version",
            return_value=1,
        ) as replicate_mock:
            copied = version_service.replicate_version(
                db,
                "sample_entity",
                source_version="0.0.0",
                target_version="0.0.1",
                confirm_non_empty_target=True,
            )
        assert copied == 1
        replicate_mock.assert_called_once()
