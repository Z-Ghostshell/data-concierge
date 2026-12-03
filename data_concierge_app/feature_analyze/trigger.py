"""Trigger signal_json_analyze pipeline for a signal entity."""

from __future__ import annotations

from typing import Any

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy.orm import Session

from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.engine.dispatcher import get_dispatcher
from data_concierge_app.engine.executor import Executor

SIGNAL_JSON_ANALYZE_PIPELINE = "signal_json_analyze"


def get_analyze_pipeline(db: Session) -> Pipeline:
    pipeline = db.query(Pipeline).filter(Pipeline.name == SIGNAL_JSON_ANALYZE_PIPELINE).first()
    if pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Pipeline {SIGNAL_JSON_ANALYZE_PIPELINE!r} not loaded. "
                "Ensure the data-concierge API has loaded pipelines from config-assets "
                "(auto-load on deploy) or run: data-concierge pipeline load "
                "examples/pipelines/templates/signal/"
                "signal_json_analyze.yaml"
            ),
        )
    return pipeline


def trigger_signal_analyze(
    db: Session,
    slug: str,
    *,
    sample_size: int,
    key_prefix: str | None,
    regenerate_plan: bool,
    plan_prompt_suffix: str | None = None,
    background_tasks: BackgroundTasks,
) -> dict[str, Any]:
    pipeline = get_analyze_pipeline(db)
    context: dict[str, Any] = {
        "signal_slug": slug,
        "sample_size": sample_size,
        "key_prefix": key_prefix or "",
        "regenerate_plan": regenerate_plan,
    }
    if plan_prompt_suffix and plan_prompt_suffix.strip():
        context["plan_prompt_suffix"] = plan_prompt_suffix.strip()
    executor = Executor(db)
    run = executor.create_run(pipeline, context)
    db.commit()
    db.refresh(run)
    background_tasks.add_task(get_dispatcher().dispatch, run.id)
    return {
        "run_id": run.id,
        "pipeline_id": pipeline.id,
        "pipeline_name": pipeline.name,
    }
