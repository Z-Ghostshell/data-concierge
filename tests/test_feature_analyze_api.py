from __future__ import annotations

import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_concierge_app.app import create_app
from data_concierge_app.database.connection import get_db
from data_concierge_app.database.models.feature_extraction_plan import FeatureExtractionPlan
from data_concierge_app.database.models.feature_stack_snapshot import FeatureStackSnapshot
from data_concierge_app.database.models.signal_backend import SignalBackend
from data_concierge_app.database.models.signal_entity import SignalEntity
from data_concierge_app.feature_analyze.repository import create_plan, create_snapshot
from tests.catalog_tables import create_signal_catalog_tables

SAMPLE_DSL = {
    "version": 1,
    "features": [
        {
            "name": "temp_max_c",
            "path": "$.temp_max_c",
            "dtype": "float",
            "stats": ["count", "null_rate", "min", "max"],
        }
    ],
}


def _feature_db() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    create_signal_catalog_tables(engine)
    FeatureExtractionPlan.__table__.create(engine, checkfirst=True)
    FeatureStackSnapshot.__table__.create(engine, checkfirst=True)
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
        id=str(uuid.uuid4()),
        slug="weather",
        display_name="Weather",
        entity_type="document",
        backend_id="default",
        table_name="sig_weather",
    )
    session.add(entity)
    session.commit()
    return session


def test_feature_plan_and_stack_read(admin_env: str) -> None:
    db = _feature_db()
    entity = db.query(SignalEntity).filter(SignalEntity.slug == "weather").first()
    assert entity is not None
    plan = create_plan(db, signal_entity_id=entity.id, dsl=SAMPLE_DSL)
    create_snapshot(
        db,
        signal_entity_id=entity.id,
        plan=plan,
        statistics={"temp_max_c": {"count": 10}},
        sample_size=10,
    )
    db.commit()

    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    plan_resp = client.get("/api/v1/signals/entities/weather/feature-plan/latest")
    assert plan_resp.status_code == 200
    assert plan_resp.json()["version"] == 1

    stack_resp = client.get("/api/v1/signals/entities/weather/feature-stack/latest")
    assert stack_resp.status_code == 200
    assert stack_resp.json()["statistics"]["temp_max_c"]["count"] == 10


def test_feature_stack_execute_dry_run(admin_env: str) -> None:
    db = _feature_db()
    app = create_app()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    with (
        patch(
            "data_concierge_app.feature_analyze.service.sample_signal_payloads",
            return_value=([{"temp_max_c": 30.0}, {"temp_max_c": 32.0}], "entity-id"),
        ),
        patch(
            "data_concierge_app.routers.signals.run_analysis",
            return_value={
                "signal_slug": "weather",
                "sample_size": 2,
                "key_prefix": None,
                "plan_version": 1,
                "plan_dsl": SAMPLE_DSL,
                "statistics": {"temp_max_c": {"count": 2}},
                "snapshot_id": None,
            },
        ),
    ):
        resp = client.post(
            "/api/v1/signals/entities/weather/feature-stack/execute",
            json={"dsl": SAMPLE_DSL, "sample_size": 10},
            headers={"X-Data-Concierge-Admin-Key": admin_env},
        )
    assert resp.status_code == 200
    assert resp.json()["statistics"]["temp_max_c"]["count"] == 2
