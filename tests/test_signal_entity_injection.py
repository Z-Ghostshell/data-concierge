from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_concierge_app.database.models.signal_backend import SignalBackend
from data_concierge_app.database.models.signal_entity import SignalEntity
from data_concierge_app.signal_entity_injection import (
    apply_signal_entity_injections,
    resolve_injection_spec,
    validate_injection_spec,
)
from data_concierge_app.signal_store.schemas.weather_forecast import (
    WEATHER_ENTITY_SLUG,
    WEATHER_FORECAST_PAYLOAD_SCHEMA,
)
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


def test_resolve_injection_spec_from_schema_module() -> None:
    schema, hint = resolve_injection_spec({"schema_module": "weather_forecast"})
    assert schema == WEATHER_FORECAST_PAYLOAD_SCHEMA
    assert hint is not None
    assert "openmeteo" in hint


def test_validate_injection_spec_weather() -> None:
    errors = validate_injection_spec(
        {
            "slug": WEATHER_ENTITY_SLUG,
            "display_name": "Weather",
            "entity_type": "document",
            "schema_module": "weather_forecast",
        },
        label="inj[0]",
    )
    assert errors == []


def test_apply_signal_entity_injections_idempotent(catalog_db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "data_concierge_app.signal_entity_injection.ensure_entity_table",
        lambda _table: None,
    )
    monkeypatch.setattr(
        "data_concierge_app.signal_entity_injection.upgrade_entity_table_version_column",
        lambda _table, engine=None: None,
    )
    spec = {
        "slug": WEATHER_ENTITY_SLUG,
        "display_name": "Weather forecast (daily)",
        "entity_type": "document",
        "schema_module": "weather_forecast",
    }
    created = apply_signal_entity_injections(catalog_db, [spec])
    assert created == [WEATHER_ENTITY_SLUG]

    again = apply_signal_entity_injections(catalog_db, [spec])
    assert again == []


def test_validate_injection_spec_rejects_unknown_inspector() -> None:
    errors = validate_injection_spec(
        {
            "slug": "geo_cost_factors",
            "display_name": "Geo cost factors",
            "entity_type": "document",
            "schema_module": "weather_forecast",
            "viewer_inspector_id": "not_real",
        },
        label="inj[0]",
    )
    assert any("Unknown inspector_id" in e for e in errors)


def test_apply_signal_entity_injections_sets_viewer_inspector(
    catalog_db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "data_concierge_app.signal_entity_injection.ensure_entity_table",
        lambda _table: None,
    )
    monkeypatch.setattr(
        "data_concierge_app.signal_entity_injection.upgrade_entity_table_version_column",
        lambda _table, engine=None: None,
    )
    spec = {
        "slug": "weather_forecast",
        "display_name": "Weather forecast",
        "entity_type": "document",
        "schema_module": "weather_forecast",
        "viewer_inspector_id": "generic_json",
    }
    created = apply_signal_entity_injections(catalog_db, [spec])
    assert created == ["weather_forecast"]
    row = catalog_db.query(SignalEntity).filter_by(slug="weather_forecast").one()
    assert row.viewer_inspector_id == "generic_json"
