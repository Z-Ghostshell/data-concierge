"""Run management routes: trigger, status, logs."""

from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from data_concierge_app.artifacts.browser import (
    hint_paths_from_materialized,
    list_run_artifacts,
    list_step_artifacts,
    read_run_artifact,
    read_step_artifact,
)
from data_concierge_app.database.connection import get_db
from data_concierge_app.database.enums import NodeExecutionStatus, RunStatus
from data_concierge_app.database.models.node_execution import NodeExecution
from data_concierge_app.database.models.run import Run
from data_concierge_app.database.models.run_log_line import RunLogLine
from data_concierge_app.engine.dispatcher import KubeDispatchError, get_dispatcher, is_kube_worker_mode
from data_concierge_app.engine.executor import ExecutionError, Executor
from data_concierge_app.engine.pipeline_service import get_pipeline_by_id_or_name
from data_concierge_app.run_environment import build_node_step_environment, build_run_environment
from data_concierge_app.schemas.artifact import ArtifactContentResponse, ArtifactListResponse
from data_concierge_app.schemas.run import (
    NodeExecutionResponse,
    ProgressView,
    RunDetailResponse,
    RunLogLineResponse,
    RunLogsResponse,
    RunResponse,
    RunTriggerRequest,
)
from data_concierge_app.schemas.run_environment import RunEnvironmentResponse, RunNodeEnvironment

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["runs"])


def _schedule_run_dispatch(run_id: str, background_tasks: BackgroundTasks) -> None:
    dispatcher = get_dispatcher()
    if is_kube_worker_mode():
        try:
            dispatcher.dispatch(run_id)
        except KubeDispatchError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return
    background_tasks.add_task(dispatcher.dispatch, run_id)


@router.post("/pipelines/{pipeline_id}/runs", response_model=RunResponse, status_code=201)
def trigger_run(
    pipeline_id: str,
    req: RunTriggerRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RunResponse:
    pipeline = get_pipeline_by_id_or_name(db, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    executor = Executor(db)
    run = executor.create_run(pipeline, req.context, req.target_node_id, req.node_env)
    db.commit()
    db.refresh(run)

    _schedule_run_dispatch(run.id, background_tasks)

    return RunResponse(
        id=run.id,
        pipeline_id=run.pipeline_id,
        pipeline_name=pipeline.name,
        status=run.status,
        context=run.context,
        node_env=run.node_env,
        target_node_id=run.target_node_id,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
    )


@router.get("/pipelines/{pipeline_id}/runs", response_model=list[RunResponse])
def list_runs(pipeline_id: str, limit: int = 50, db: Session = Depends(get_db)) -> list[RunResponse]:
    pipeline = get_pipeline_by_id_or_name(db, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    runs = db.query(Run).filter(Run.pipeline_id == pipeline_id).order_by(Run.created_at.desc()).limit(limit).all()
    return [
        RunResponse(
            id=r.id,
            pipeline_id=r.pipeline_id,
            pipeline_name=pipeline.name,
            status=r.status,
            context=r.context,
            node_env=r.node_env,
            target_node_id=r.target_node_id,
            started_at=r.started_at,
            finished_at=r.finished_at,
            created_at=r.created_at,
        )
        for r in runs
    ]


@router.get("/runs", response_model=list[RunResponse])
def list_all_runs(limit: int = 50, db: Session = Depends(get_db)) -> list[RunResponse]:
    runs = db.query(Run).order_by(Run.created_at.desc()).limit(limit).all()
    return [
        RunResponse(
            id=r.id,
            pipeline_id=r.pipeline_id,
            pipeline_name=r.pipeline.name if r.pipeline else None,
            status=r.status,
            context=r.context,
            node_env=r.node_env,
            target_node_id=r.target_node_id,
            started_at=r.started_at,
            finished_at=r.finished_at,
            created_at=r.created_at,
        )
        for r in runs
    ]


@router.get("/runs/{run_id}", response_model=RunDetailResponse)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunDetailResponse:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    return RunDetailResponse(
        id=run.id,
        pipeline_id=run.pipeline_id,
        pipeline_name=run.pipeline.name if run.pipeline else None,
        status=run.status,
        context=run.context,
        node_env=run.node_env,
        target_node_id=run.target_node_id,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
        node_executions=[_node_execution_response(run.id, ne) for ne in run.node_executions],
        progress=_run_level_progress(run),
    )


def _snapshot_to_progress_view(snapshot) -> ProgressView:
    extra = snapshot.extra or {}
    return ProgressView(
        message=snapshot.message,
        processed=snapshot.processed,
        total=snapshot.total,
        node_id=extra.get("node_id"),
        phase=extra.get("phase"),
        updated_at=snapshot.updated_at,
    )


def _node_progress(run_id: str, node_id: str, *, node_status: str) -> ProgressView | None:
    """Live progress for a single node when it is still running."""
    if node_status != NodeExecutionStatus.RUNNING.value:
        return None
    from data_concierge_app.engine.worker_state import get_node_progress

    snapshot = get_node_progress(run_id, node_id)
    if snapshot is None:
        return None
    return _snapshot_to_progress_view(snapshot)


def _node_execution_response(run_id: str, ne) -> NodeExecutionResponse:
    return NodeExecutionResponse(
        id=ne.id,
        node_id=ne.node_id,
        node_type=ne.node_type,
        status=ne.status,
        error_message=ne.error_message,
        artifact_path=ne.artifact_path,
        duration_ms=ne.duration_ms,
        started_at=ne.started_at,
        finished_at=ne.finished_at,
        progress=_node_progress(run_id, ne.node_id, node_status=ne.status),
    )


def _run_level_progress(run: Run) -> ProgressView | None:
    """First running node's live progress (backward compat for simple clients)."""
    if run.status not in (RunStatus.PENDING.value, RunStatus.RUNNING.value):
        return None
    for ne in run.node_executions:
        if ne.status == NodeExecutionStatus.RUNNING.value:
            progress = _node_progress(run.id, ne.node_id, node_status=ne.status)
            if progress is not None:
                return progress
    return None


@router.get("/runs/{run_id}/logs", response_model=RunLogsResponse)
def get_run_logs(
    run_id: str,
    after_seq: int = 0,
    limit: int = 500,
    db: Session = Depends(get_db),
) -> RunLogsResponse:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    if after_seq < 0:
        raise HTTPException(status_code=400, detail="after_seq must be >= 0")

    page_limit = min(max(limit, 1), 500)
    rows = db.query(RunLogLine).filter(RunLogLine.run_id == run_id, RunLogLine.id > after_seq).order_by(RunLogLine.id).limit(page_limit + 1).all()
    has_more = len(rows) > page_limit
    if has_more:
        rows = rows[:page_limit]

    lines = [
        RunLogLineResponse(
            seq=row.id,
            ts=row.created_at,
            level=row.level,
            logger=row.logger,
            node_id=row.node_id,
            message=row.message,
        )
        for row in rows
    ]
    next_after_seq = rows[-1].id if rows else after_seq
    return RunLogsResponse(lines=lines, next_after_seq=next_after_seq, has_more=has_more)


@router.get("/runs/{run_id}/environment", response_model=RunEnvironmentResponse)
def get_run_environment(run_id: str, db: Session = Depends(get_db)) -> RunEnvironmentResponse:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return build_run_environment(run, db)


@router.get("/runs/{run_id}/artifacts", response_model=ArtifactListResponse)
def list_run_artifact_files(run_id: str, db: Session = Depends(get_db)) -> ArtifactListResponse:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    pipeline_name = run.pipeline.name if run.pipeline else "unknown"
    return list_run_artifacts(
        pipeline_id=run.pipeline_id,
        run_id=run.id,
        pipeline_name=pipeline_name,
    )


@router.get("/runs/{run_id}/artifacts/content", response_model=ArtifactContentResponse)
def get_run_artifact_content(
    run_id: str,
    path: str,
    db: Session = Depends(get_db),
) -> ArtifactContentResponse:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    if not path.strip():
        raise HTTPException(status_code=400, detail="path query parameter is required")
    pipeline_name = run.pipeline.name if run.pipeline else "unknown"
    try:
        return read_run_artifact(
            pipeline_id=run.pipeline_id,
            run_id=run.id,
            pipeline_name=pipeline_name,
            relative_path=path,
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Artifact file not found") from None
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/runs/{run_id}/artifacts/hints")
def get_run_artifact_hints(run_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return hint_paths_from_materialized(run.pipeline_id, run.id)


def _find_node_execution(run_id: str, node_id: str, db: Session) -> tuple[Run, NodeExecution]:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    ne = next((n for n in run.node_executions if n.node_id == node_id), None)
    if ne is None:
        raise HTTPException(status_code=404, detail="Step not found in this run")
    return run, ne


@router.get("/runs/{run_id}/steps/{node_id}", response_model=NodeExecutionResponse)
def get_run_step(run_id: str, node_id: str, db: Session = Depends(get_db)) -> NodeExecutionResponse:
    _run, ne = _find_node_execution(run_id, node_id, db)
    return _node_execution_response(run_id, ne)


@router.get("/runs/{run_id}/steps/{node_id}/logs", response_model=RunLogsResponse)
def get_run_step_logs(
    run_id: str,
    node_id: str,
    after_seq: int = 0,
    limit: int = 500,
    db: Session = Depends(get_db),
) -> RunLogsResponse:
    _run, _ne = _find_node_execution(run_id, node_id, db)

    if after_seq < 0:
        raise HTTPException(status_code=400, detail="after_seq must be >= 0")

    page_limit = min(max(limit, 1), 500)
    rows = (
        db.query(RunLogLine)
        .filter(RunLogLine.run_id == run_id, RunLogLine.node_id == node_id, RunLogLine.id > after_seq)
        .order_by(RunLogLine.id)
        .limit(page_limit + 1)
        .all()
    )
    has_more = len(rows) > page_limit
    if has_more:
        rows = rows[:page_limit]

    lines = [
        RunLogLineResponse(
            seq=row.id,
            ts=row.created_at,
            level=row.level,
            logger=row.logger,
            node_id=row.node_id,
            message=row.message,
        )
        for row in rows
    ]
    next_after_seq = rows[-1].id if rows else after_seq
    return RunLogsResponse(lines=lines, next_after_seq=next_after_seq, has_more=has_more)


@router.get("/runs/{run_id}/steps/{node_id}/environment", response_model=RunNodeEnvironment)
def get_run_step_environment(run_id: str, node_id: str, db: Session = Depends(get_db)) -> RunNodeEnvironment:
    run, _ne = _find_node_execution(run_id, node_id, db)
    result = build_node_step_environment(run, node_id, db)
    if result is None:
        raise HTTPException(status_code=404, detail="Step not found in this run")
    return result


@router.get("/runs/{run_id}/steps/{node_id}/artifacts", response_model=ArtifactListResponse)
def list_run_step_artifact_files(run_id: str, node_id: str, db: Session = Depends(get_db)) -> ArtifactListResponse:
    run, _ne = _find_node_execution(run_id, node_id, db)
    pipeline_name = run.pipeline.name if run.pipeline else "unknown"
    return list_step_artifacts(
        pipeline_id=run.pipeline_id,
        run_id=run.id,
        pipeline_name=pipeline_name,
        node_id=node_id,
    )


@router.get("/runs/{run_id}/steps/{node_id}/artifacts/content", response_model=ArtifactContentResponse)
def get_run_step_artifact_content(
    run_id: str,
    node_id: str,
    path: str,
    db: Session = Depends(get_db),
) -> ArtifactContentResponse:
    run, _ne = _find_node_execution(run_id, node_id, db)
    if not path.strip():
        raise HTTPException(status_code=400, detail="path query parameter is required")
    pipeline_name = run.pipeline.name if run.pipeline else "unknown"
    try:
        return read_step_artifact(
            pipeline_id=run.pipeline_id,
            run_id=run.id,
            pipeline_name=pipeline_name,
            node_id=node_id,
            relative_path=path,
        )
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Artifact file not found") from None
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/runs/{run_id}/cancel", response_model=RunDetailResponse)
def cancel_run(run_id: str, db: Session = Depends(get_db)) -> RunDetailResponse:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    executor = Executor(db)
    try:
        executor.request_cancel_run(run)
    except ExecutionError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    db.refresh(run)
    return get_run(run_id, db)


@router.post("/runs/{run_id}/steps/{node_id}/cancel", response_model=RunDetailResponse)
def cancel_run_step(run_id: str, node_id: str, db: Session = Depends(get_db)) -> RunDetailResponse:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    executor = Executor(db)
    try:
        executor.request_cancel(run, node_id)
    except ExecutionError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    db.refresh(run)
    return get_run(run_id, db)


@router.post("/runs/{run_id}/steps/{node_id}/restart", response_model=RunDetailResponse)
def restart_run_step(
    run_id: str,
    node_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RunDetailResponse:
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    executor = Executor(db)
    try:
        executor.request_restart(run, node_id)
    except ExecutionError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    db.refresh(run)
    _schedule_run_dispatch(run.id, background_tasks)
    return get_run(run_id, db)
