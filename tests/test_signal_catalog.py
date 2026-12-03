from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_concierge_app.database.models.signal_backend import SignalBackend
from data_concierge_app.signal_store import catalog
from tests.catalog_tables import create_signal_catalog_tables


@pytest.fixture
def catalog_db() -> Session:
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
    session.commit()
    try:
        yield session
    finally:
        session.close()


def test_create_and_soft_delete_entity(catalog_db: Session) -> None:
    row = catalog.create_entity(
        catalog_db,
        slug="sample_entity",
        display_name="Sample property",
        entity_type="document",
    )
    catalog_db.commit()
    assert row.table_name == "sig_sample_entity"

    listed = catalog.list_entities(catalog_db)
    assert len(listed) == 1

    deleted = catalog.soft_delete_entity(catalog_db, "sample_entity")
    assert deleted is not None
    catalog_db.commit()

    assert catalog.get_entity_by_slug(catalog_db, "sample_entity", active_only=True) is None
    assert catalog.get_entity_by_slug(catalog_db, "sample_entity", active_only=False) is not None


def test_reject_non_document_type(catalog_db: Session) -> None:
    with pytest.raises(ValueError, match="not writable"):
        catalog.create_entity(
            catalog_db,
            slug="ts_series",
            display_name="TS",
            entity_type="timeseries",
        )
