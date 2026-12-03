from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_concierge_app.database.models.node_env import NodeEnv
from data_concierge_app.database.models.node_env_variable import NodeEnvVariable
from data_concierge_app.database.models.node_execution import NodeExecution
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.database.models.run_log_line import RunLogLine
from data_concierge_app.database.models.signal_backend import SignalBackend
from data_concierge_app.settings import get_settings
from tests.catalog_tables import create_signal_catalog_tables


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kw):  # noqa: ARG001
    return "JSON"


@pytest.fixture
def db() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    NodeEnv.__table__.create(engine, checkfirst=True)
    NodeEnvVariable.__table__.create(engine, checkfirst=True)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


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


@pytest.fixture
def db_session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Pipeline.__table__.create(engine, checkfirst=True)
    Run.__table__.create(engine, checkfirst=True)
    NodeExecution.__table__.create(engine, checkfirst=True)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def run_log_db() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Pipeline.__table__.create(engine, checkfirst=True)
    Run.__table__.create(engine, checkfirst=True)
    NodeExecution.__table__.create(engine, checkfirst=True)
    RunLogLine.__table__.create(engine, checkfirst=True)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def admin_env(monkeypatch: pytest.MonkeyPatch) -> str:
    key = "test-admin-key"
    monkeypatch.setenv("DATA_CONCIERGE_ADMIN_API_KEY", key)
    get_settings.cache_clear()
    yield key
    get_settings.cache_clear()
