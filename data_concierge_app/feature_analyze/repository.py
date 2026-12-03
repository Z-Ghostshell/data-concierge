"""Persistence for feature plans and stack snapshots."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import desc
from sqlalchemy.orm import Session

from data_concierge_app.database.models.feature_extraction_plan import FeatureExtractionPlan
from data_concierge_app.database.models.feature_stack_snapshot import FeatureStackSnapshot


def next_plan_version(db: Session, signal_entity_id: str) -> int:
    latest = (
        db.query(FeatureExtractionPlan.version)
        .filter(FeatureExtractionPlan.signal_entity_id == signal_entity_id)
        .order_by(desc(FeatureExtractionPlan.version))
        .first()
    )
    return (latest[0] + 1) if latest else 1


def get_latest_plan(db: Session, signal_entity_id: str) -> FeatureExtractionPlan | None:
    return (
        db.query(FeatureExtractionPlan)
        .filter(FeatureExtractionPlan.signal_entity_id == signal_entity_id)
        .order_by(desc(FeatureExtractionPlan.version))
        .first()
    )


def list_plan_versions(db: Session, signal_entity_id: str, *, limit: int = 50) -> list[FeatureExtractionPlan]:
    return (
        db.query(FeatureExtractionPlan)
        .filter(FeatureExtractionPlan.signal_entity_id == signal_entity_id)
        .order_by(desc(FeatureExtractionPlan.version))
        .limit(limit)
        .all()
    )


def delete_all_plans(db: Session, signal_entity_id: str) -> int:
    deleted = db.query(FeatureExtractionPlan).filter(FeatureExtractionPlan.signal_entity_id == signal_entity_id).delete(synchronize_session=False)
    db.flush()
    return int(deleted)


def create_plan(
    db: Session,
    *,
    signal_entity_id: str,
    dsl: dict[str, Any],
    analyzer_type: str = "json_feature",
    created_by_run_id: str | None = None,
    version: int | None = None,
) -> FeatureExtractionPlan:
    ver = version if version is not None else next_plan_version(db, signal_entity_id)
    row = FeatureExtractionPlan(
        id=str(uuid.uuid4()),
        signal_entity_id=signal_entity_id,
        version=ver,
        dsl=dsl,
        analyzer_type=analyzer_type,
        created_by_run_id=created_by_run_id,
    )
    db.add(row)
    db.flush()
    return row


def get_latest_snapshot(db: Session, signal_entity_id: str) -> FeatureStackSnapshot | None:
    return (
        db.query(FeatureStackSnapshot)
        .filter(FeatureStackSnapshot.signal_entity_id == signal_entity_id)
        .order_by(desc(FeatureStackSnapshot.created_at))
        .first()
    )


def list_snapshots(db: Session, signal_entity_id: str, *, limit: int = 50) -> list[FeatureStackSnapshot]:
    return (
        db.query(FeatureStackSnapshot)
        .filter(FeatureStackSnapshot.signal_entity_id == signal_entity_id)
        .order_by(desc(FeatureStackSnapshot.created_at))
        .limit(limit)
        .all()
    )


def create_snapshot(
    db: Session,
    *,
    signal_entity_id: str,
    plan: FeatureExtractionPlan,
    statistics: dict[str, Any],
    sample_size: int,
    key_prefix: str | None = None,
    run_id: str | None = None,
) -> FeatureStackSnapshot:
    row = FeatureStackSnapshot(
        id=str(uuid.uuid4()),
        signal_entity_id=signal_entity_id,
        plan_id=plan.id,
        plan_version=plan.version,
        run_id=run_id,
        sample_size=sample_size,
        key_prefix=key_prefix,
        statistics=statistics,
    )
    db.add(row)
    db.flush()
    return row
