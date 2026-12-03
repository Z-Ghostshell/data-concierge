"""Orchestration for signal feature analyze and dry-run."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from data_concierge_app.feature_analyze.dsl_models import FeatureExtractionPlan
from data_concierge_app.feature_analyze.repository import create_plan, create_snapshot, get_latest_plan
from data_concierge_app.feature_analyze.stats import compute_statistics
from data_concierge_app.feature_analyze.validate_samples import MixedShapeError, validate_plan_against_samples
from data_concierge_app.signal_store import catalog
from data_concierge_app.signal_store import repository as signal_repo
from data_concierge_app.signal_store.connection import get_signal_store_session
from data_concierge_app.signal_store.version_service import resolve_read_version

DEFAULT_SAMPLE_SIZE = 100
MIN_SAMPLE_SIZE = 10
MAX_SAMPLE_SIZE = 500


def clamp_sample_size(n: int | None) -> int:
    if n is None:
        return DEFAULT_SAMPLE_SIZE
    return max(MIN_SAMPLE_SIZE, min(n, MAX_SAMPLE_SIZE))


def sample_signal_payloads(
    db: Session,
    slug: str,
    *,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    key_prefix: str | None = None,
) -> tuple[list[dict[str, Any]], str]:
    entity = catalog.get_entity_by_slug(db, slug, active_only=True)
    if entity is None:
        raise ValueError(f"signal entity {slug!r} not found")
    size = clamp_sample_size(sample_size)
    read_version = resolve_read_version(entity)
    with get_signal_store_session() as signal_db:
        payloads = signal_repo.sample_payloads(
            signal_db,
            entity.table_name,
            version=read_version,
            limit=size,
            key_prefix=key_prefix,
        )
    return payloads, entity.id


def _normalize_plan_prompt_suffix(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


async def resolve_or_create_plan(
    db: Session,
    *,
    entity_id: str,
    signal_slug: str,
    payloads: list[dict[str, Any]],
    payload_schema: dict[str, Any] | None,
    regenerate_plan: bool,
    run_id: str | None = None,
    dsl_override: dict[str, Any] | None = None,
    plan_prompt_suffix: str | None = None,
) -> FeatureExtractionPlan:
    if dsl_override is not None:
        plan = FeatureExtractionPlan.from_dsl(dsl_override)
        validate_plan_against_samples(payloads, plan)
        return plan

    if not regenerate_plan:
        existing = get_latest_plan(db, entity_id)
        if existing is not None:
            return FeatureExtractionPlan.from_dsl(existing.dsl)

    if not payloads:
        raise ValueError("no signal rows to sample; cannot generate feature plan")

    from data_concierge_app.feature_analyze.llm_plan import generate_plan_via_llm

    plan = await generate_plan_via_llm(
        payloads,
        signal_slug=signal_slug,
        payload_schema=payload_schema,
        plan_prompt_suffix=_normalize_plan_prompt_suffix(plan_prompt_suffix),
    )
    validate_plan_against_samples(payloads, plan)
    create_plan(
        db,
        signal_entity_id=entity_id,
        dsl=plan.to_dsl(),
        created_by_run_id=run_id,
    )
    return plan


async def run_analysis(
    db: Session,
    slug: str,
    *,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    key_prefix: str | None = None,
    regenerate_plan: bool = False,
    run_id: str | None = None,
    dsl_override: dict[str, Any] | None = None,
    persist_snapshot: bool = True,
    plan_prompt_suffix: str | None = None,
) -> dict[str, Any]:
    entity = catalog.get_entity_by_slug(db, slug, active_only=True)
    if entity is None:
        raise ValueError(f"signal entity {slug!r} not found")

    size = clamp_sample_size(sample_size)
    payloads, _ = sample_signal_payloads(db, slug, sample_size=size, key_prefix=key_prefix)

    plan = await resolve_or_create_plan(
        db,
        entity_id=entity.id,
        signal_slug=slug,
        payloads=payloads,
        payload_schema=entity.payload_schema,
        regenerate_plan=regenerate_plan,
        run_id=run_id,
        dsl_override=dsl_override,
        plan_prompt_suffix=plan_prompt_suffix,
    )
    validate_plan_against_samples(payloads, plan)
    statistics = compute_statistics(payloads, plan)

    snapshot_id = None
    plan_row = get_latest_plan(db, entity.id)
    if persist_snapshot and plan_row is not None:
        snap = create_snapshot(
            db,
            signal_entity_id=entity.id,
            plan=plan_row,
            statistics=statistics,
            sample_size=len(payloads),
            key_prefix=key_prefix,
            run_id=run_id,
        )
        snapshot_id = snap.id

    return {
        "signal_slug": slug,
        "sample_size": len(payloads),
        "key_prefix": key_prefix,
        "plan_version": plan_row.version if plan_row else plan.version,
        "plan_dsl": plan.to_dsl(),
        "statistics": statistics,
        "snapshot_id": snapshot_id,
    }


__all__ = ["MixedShapeError", "run_analysis", "sample_signal_payloads", "clamp_sample_size"]
