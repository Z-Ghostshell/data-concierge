"""Shared SQLite catalog table setup for signal-store API tests."""

from __future__ import annotations

from sqlalchemy.engine import Engine

from data_concierge_app.database.models.signal_backend import SignalBackend
from data_concierge_app.database.models.signal_entity import SignalEntity
from data_concierge_app.database.models.signal_entity_version import SignalEntityVersion


def create_signal_catalog_tables(engine: Engine) -> None:
    SignalBackend.__table__.create(engine, checkfirst=True)
    SignalEntity.__table__.create(engine, checkfirst=True)
    SignalEntityVersion.__table__.create(engine, checkfirst=True)
