"""DAG executor: resolves dependencies, runs nodes, tracks execution state."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from data_concierge_app._vendor.env_context import normalize_env_name
from data_concierge_app.database.connection import get_db_session
from data_concierge_app.database.enums import NodeExecutionStatus, RunStatus
from data_concierge_app.database.models.node_execution import NodeExecution
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.cancel import RunCancelled, is_node_cancel_requested
from data_concierge_app.engine.context import RunContext
from data_concierge_app.engine.dag import (
    build_edge_map,
    get_cancel_node_ids,
    get_execution_plan,
    get_parallel_groups,
)
from data_concierge_app.engine.materializer import Materializer
from data_concierge_app.engine.registry import get_registry
from data_concierge_app.engine.worker_id import get_worker_id
from data_concierge_app.engine.worker_state import clear_node_progress
from data_concierge_app.node_env_context import node_env_scope, resolve_node_env_name
from data_concierge_app.run_context import merge_run_context
from data_concierge_app.run_logging import (
    log_node_finished,
    log_node_retry,
    log_node_started,
    log_run_finished,
    log_run_started,
    node_log_scope,
    run_log_scope,
)
from data_concierge_app.schemas.pipeline import EdgeDefinition, NodeDefinition, PipelineDefinition
from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)


class ExecutionError(Exception):
    pass


_TERMINAL_NODE_STATUSES = frozenset(
    {
        NodeExecutionStatus.SUCCESS.value,
        NodeExecutionStatus.FAILED.value,
        NodeExecutionStatus.SKIPPED.value,
        NodeExecutionStatus.CANCELLED.value,
    }
)

_ACTIVE_RUN_STATUSES = frozenset(
    {
        RunStatus.PENDING.value,
        RunStatus.RUNNING.value,
    }
)

_RESTARTABLE_RUN_STATUSES = frozenset(
    {
        RunStatus.CANCELLED.value,
        RunStatus.FAILED.value,
        RunStatus.SUCCESS.value,
    }
)

_RESTARTABLE_NODE_STATUSES = frozenset(
    {
        NodeExecutionStatus.CANCELLED.value,
        NodeExecutionStatus.FAILED.value,
        NodeExecutionStatus.SKIPPED.value,
        NodeExecutionStatus.SUCCESS.value,
    }
)


class Executor:
    def __init__(self, db: Session):
        self.db = db
        self.registry = get_registry()
        self.materializer = Materializer()
        self._last_heartbeat_at: float = 0.0

    def _stamp_run_running(self, run: Run) -> None:
        now = datetime.now(UTC)
        run.worker_id = get_worker_id()
        run.heartbeat_at = now
        self._last_heartbeat_at = time.monotonic()

    def _maybe_refresh_heartbeat(self, run: Run) -> None:
        settings = get_settings()
        interval = settings.WORKER_HEARTBEAT_INTERVAL_SECONDS
        now_mono = time.monotonic()
        if now_mono - self._last_heartbeat_at < interval:
            return
        run.heartbeat_at = datetime.now(UTC)
        self.db.commit()
        self._last_heartbeat_at = now_mono

    def create_run(
        self,
        pipeline: Pipeline,
        context: dict[str, Any] | None = None,
        target_node_id: str | None = None,
        node_env: str | None = None,
    ) -> Run:
        run = Run(
            id=str(uuid.uuid4()),
            pipeline_id=pipeline.id,
            status=RunStatus.PENDING.value,
            context=context or {},
            node_env=normalize_env_name(node_env),
            target_node_id=target_node_id,
        )
        self.db.add(run)
        return run

    def request_cancel(self, run: Run, node_id: str) -> None:
        if run.status not in _ACTIVE_RUN_STATUSES:
            raise ExecutionError(f"Run cannot be cancelled in status {run.status}")

        pipeline = run.pipeline
        definition = self._load_definition(pipeline)
        execution_plan = get_execution_plan(definition.nodes, definition.edges, run.target_node_id)
        if node_id not in execution_plan:
            raise ExecutionError(f"Node {node_id} is not part of this run")

        ne_map = {ne.node_id: ne for ne in run.node_executions}
        target_ne = ne_map.get(node_id)
        if not target_ne:
            run.cancel_from_node_id = node_id
            run.status = RunStatus.CANCELLED.value
            run.finished_at = datetime.now(UTC)
            self.db.commit()
            self._delete_kube_job_if_needed(run)
            return
        if target_ne.status in _TERMINAL_NODE_STATUSES:
            raise ExecutionError(f"Node {node_id} is already finished")

        cancel_set = get_cancel_node_ids(definition.nodes, definition.edges, node_id, execution_plan)
        run.cancel_from_node_id = node_id
        now = datetime.now(UTC)

        for ne in run.node_executions:
            if ne.node_id in cancel_set and ne.status in {
                NodeExecutionStatus.PENDING.value,
                NodeExecutionStatus.RUNNING.value,
            }:
                ne.status = NodeExecutionStatus.CANCELLED.value
                ne.finished_at = now

        if run.status in {RunStatus.RUNNING.value, RunStatus.PENDING.value}:
            run.status = RunStatus.CANCELLED.value
            run.finished_at = now

        self.db.commit()
        self._delete_kube_job_if_needed(run)

    def request_cancel_run(self, run: Run) -> None:
        if run.status not in _ACTIVE_RUN_STATUSES:
            raise ExecutionError(f"Run cannot be cancelled in status {run.status}")

        pipeline = run.pipeline
        definition = self._load_definition(pipeline)
        execution_plan = get_execution_plan(definition.nodes, definition.edges, run.target_node_id)
        ne_map = {ne.node_id: ne for ne in run.node_executions}

        active_node_ids = [
            node_id
            for node_id in execution_plan
            if ne_map.get(node_id) is None
            or ne_map[node_id].status
            in {
                NodeExecutionStatus.PENDING.value,
                NodeExecutionStatus.RUNNING.value,
            }
        ]

        if not active_node_ids:
            if not execution_plan:
                now = datetime.now(UTC)
                run.status = RunStatus.CANCELLED.value
                run.finished_at = now
                self.db.commit()
                self._delete_kube_job_if_needed(run)
                return
            self.request_cancel(run, execution_plan[0])
            return

        cancel_set: set[str] = set()
        for node_id in active_node_ids:
            cancel_set |= get_cancel_node_ids(
                definition.nodes,
                definition.edges,
                node_id,
                execution_plan,
            )

        run.cancel_from_node_id = active_node_ids[0]
        now = datetime.now(UTC)

        for ne in run.node_executions:
            if ne.node_id in cancel_set and ne.status in {
                NodeExecutionStatus.PENDING.value,
                NodeExecutionStatus.RUNNING.value,
            }:
                ne.status = NodeExecutionStatus.CANCELLED.value
                ne.finished_at = now

        for node_id in active_node_ids:
            ne = ne_map.get(node_id)
            if ne is None:
                continue
            if ne.status in {
                NodeExecutionStatus.PENDING.value,
                NodeExecutionStatus.RUNNING.value,
            }:
                ne.status = NodeExecutionStatus.CANCELLED.value
                ne.finished_at = now

        if run.status in {RunStatus.RUNNING.value, RunStatus.PENDING.value}:
            run.status = RunStatus.CANCELLED.value
            run.finished_at = now

        self.db.commit()
        self._delete_kube_job_if_needed(run)

    def _delete_kube_job_if_needed(self, run: Run) -> None:
        from data_concierge_app.engine.dispatcher import is_kube_worker_mode
        from data_concierge_app.engine.kube_jobs import delete_job

        if not is_kube_worker_mode() or not run.kube_job_name:
            return
        delete_job(run.kube_job_name)
        run.kube_job_name = None
        self.db.commit()

    def request_restart(self, run: Run, node_id: str) -> None:
        if run.status not in _RESTARTABLE_RUN_STATUSES:
            raise ExecutionError(f"Run cannot be restarted in status {run.status}")

        pipeline = run.pipeline
        definition = self._load_definition(pipeline)
        execution_plan = get_execution_plan(definition.nodes, definition.edges, run.target_node_id)
        if node_id not in execution_plan:
            raise ExecutionError(f"Node {node_id} is not part of this run")

        ne_map = {ne.node_id: ne for ne in run.node_executions}
        target_ne = ne_map.get(node_id)
        if target_ne is None:
            raise ExecutionError(f"Node execution for {node_id} not found")
        if target_ne.status not in _RESTARTABLE_NODE_STATUSES:
            raise ExecutionError(f"Node {node_id} cannot be restarted from status {target_ne.status}")

        restart_set = get_cancel_node_ids(definition.nodes, definition.edges, node_id, execution_plan)

        for nid in execution_plan:
            if nid in restart_set:
                break
            upstream = ne_map.get(nid)
            if upstream is None or upstream.status != NodeExecutionStatus.SUCCESS.value:
                raise ExecutionError(f"Upstream node {nid} must succeed before restarting {node_id}")

        for ne in run.node_executions:
            if ne.node_id in restart_set:
                ne.status = NodeExecutionStatus.PENDING.value
                ne.error_message = None
                ne.artifact_path = None
                ne.duration_ms = None
                ne.started_at = None
                ne.finished_at = None

        run.cancel_from_node_id = None
        run.status = RunStatus.PENDING.value
        run.finished_at = None
        self.db.commit()

    def _node_output_cache_path(self, ctx: RunContext, node_id: str) -> Path:
        settings = get_settings()
        return Path(settings.ARTIFACT_LOCAL_ROOT) / ctx.pipeline_id / ctx.run_id / "_outputs" / f"{node_id}.json"

    def _cache_node_output(self, ctx: RunContext, node_id: str, data: dict[str, Any]) -> None:
        if not data:
            return
        path = self._node_output_cache_path(ctx, node_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, default=str))

    def _load_cached_node_output(self, ctx: RunContext, node_id: str) -> dict[str, Any] | None:
        path = self._node_output_cache_path(ctx, node_id)
        if not path.exists():
            return None
        return json.loads(path.read_text())

    def _load_node_output_record(self, ctx: RunContext, ne: NodeExecution) -> dict[str, Any] | None:
        cached = self._load_cached_node_output(ctx, ne.node_id)
        if cached is not None:
            return cached
        if ne.artifact_path:
            return self.materializer.read(ne.artifact_path)
        return None

    async def _collect_upstream_outputs(
        self,
        ctx: RunContext,
        execution_plan: list[str],
        ne_records: dict[str, NodeExecution],
    ) -> dict[str, dict[str, Any]]:
        outputs: dict[str, dict[str, Any]] = {}
        for node_id in execution_plan:
            ne = ne_records[node_id]
            if ne.status == NodeExecutionStatus.PENDING.value:
                break
            if ne.status != NodeExecutionStatus.SUCCESS.value:
                continue
            loaded = self._load_node_output_record(ctx, ne)
            if loaded is not None:
                outputs[node_id] = loaded
        return outputs

    def _cancel_set_for_run(
        self,
        run: Run,
        definition: PipelineDefinition,
        execution_plan: list[str],
    ) -> set[str]:
        if not run.cancel_from_node_id:
            return set()
        return get_cancel_node_ids(
            definition.nodes,
            definition.edges,
            run.cancel_from_node_id,
            execution_plan,
        )

    def _mark_pending_cancelled(
        self,
        ne_records: dict[str, NodeExecution],
        cancel_set: set[str],
    ) -> None:
        now = datetime.now(UTC)
        for node_id in cancel_set:
            ne = ne_records.get(node_id)
            if ne is None:
                continue
            if ne.status == NodeExecutionStatus.PENDING.value:
                ne.status = NodeExecutionStatus.CANCELLED.value
                ne.finished_at = now

    def _is_node_cancelled(
        self,
        run: Run,
        node_id: str,
        definition: PipelineDefinition,
        execution_plan: list[str],
    ) -> bool:
        if not run.cancel_from_node_id:
            return False
        cancel_set = get_cancel_node_ids(
            definition.nodes,
            definition.edges,
            run.cancel_from_node_id,
            execution_plan,
        )
        return node_id in cancel_set

    async def execute_run(self, run: Run) -> None:
        self.registry.ensure_loaded()
        if run.node_executions:
            await self._resume_run(run)
            return
        await self._execute_new_run(run)

    async def _resume_run(self, run: Run) -> None:
        run.status = RunStatus.RUNNING.value
        run.finished_at = None
        self._stamp_run_running(run)
        self.db.commit()

        pipeline = run.pipeline
        definition = self._load_definition(pipeline)
        execution_plan = get_execution_plan(definition.nodes, definition.edges, run.target_node_id)
        node_map = {n.id: n for n in definition.nodes}
        edge_map = build_edge_map(definition.edges)
        parallel_groups = get_parallel_groups(definition.nodes, definition.edges, execution_plan)
        ne_records = {ne.node_id: ne for ne in run.node_executions}

        if not any(ne.status == NodeExecutionStatus.PENDING.value for ne in ne_records.values()):
            raise ExecutionError("No pending nodes to resume")

        effective_context = merge_run_context(pipeline.context_schema, run.context or {})
        ctx = RunContext(
            run_id=run.id,
            pipeline_id=pipeline.id,
            pipeline_name=pipeline.name,
            params=effective_context,
            node_env=run.node_env,
        )

        async with run_log_scope(run.id):
            outputs = await self._collect_upstream_outputs(ctx, execution_plan, ne_records)
            await self._run_node_groups(
                run=run,
                ctx=ctx,
                definition=definition,
                execution_plan=execution_plan,
                node_map=node_map,
                edge_map=edge_map,
                parallel_groups=parallel_groups,
                ne_records=ne_records,
                outputs=outputs,
            )

    async def _execute_new_run(self, run: Run) -> None:
        run.status = RunStatus.RUNNING.value
        run.started_at = datetime.now(UTC)
        self._stamp_run_running(run)
        self.db.commit()

        pipeline = run.pipeline
        definition = self._load_definition(pipeline)

        async with run_log_scope(run.id):
            log_run_started(pipeline.name)

            effective_context = merge_run_context(pipeline.context_schema, run.context or {})
            if effective_context != (run.context or {}):
                run.context = effective_context
                self.db.commit()

            ctx = RunContext(
                run_id=run.id,
                pipeline_id=pipeline.id,
                pipeline_name=pipeline.name,
                params=effective_context,
                node_env=run.node_env,
            )

            execution_plan = get_execution_plan(definition.nodes, definition.edges, run.target_node_id)
            node_map = {n.id: n for n in definition.nodes}
            edge_map = build_edge_map(definition.edges)
            parallel_groups = get_parallel_groups(definition.nodes, definition.edges, execution_plan)

            ne_records: dict[str, NodeExecution] = {}
            for node_id in execution_plan:
                node_def = node_map[node_id]
                ne = NodeExecution(
                    id=str(uuid.uuid4()),
                    run_id=run.id,
                    node_id=node_id,
                    node_type=node_def.type,
                    status=NodeExecutionStatus.PENDING.value,
                )
                self.db.add(ne)
                ne_records[node_id] = ne
            self.db.commit()

            self.db.refresh(run)
            if run.cancel_from_node_id:
                cancel_set = self._cancel_set_for_run(run, definition, execution_plan)
                self._mark_pending_cancelled(ne_records, cancel_set)
                self.db.commit()
                if all(ne.status in _TERMINAL_NODE_STATUSES for ne in ne_records.values()):
                    run.status = RunStatus.CANCELLED.value
                    run.finished_at = datetime.now(UTC)
                    self.db.commit()
                    log_run_finished(run.status)
                    return

            outputs: dict[str, dict[str, Any]] = {}
            await self._run_node_groups(
                run=run,
                ctx=ctx,
                definition=definition,
                execution_plan=execution_plan,
                node_map=node_map,
                edge_map=edge_map,
                parallel_groups=parallel_groups,
                ne_records=ne_records,
                outputs=outputs,
            )

    async def _run_node_groups(
        self,
        *,
        run: Run,
        ctx: RunContext,
        definition: PipelineDefinition,
        execution_plan: list[str],
        node_map: dict[str, NodeDefinition],
        edge_map: dict[str, list[EdgeDefinition]],
        parallel_groups: list[list[str]],
        ne_records: dict[str, NodeExecution],
        outputs: dict[str, dict[str, Any]],
    ) -> None:
        failed = False
        cancelled = False
        in_flight = False

        for group in parallel_groups:
            self.db.refresh(run)
            cancel_set = self._cancel_set_for_run(run, definition, execution_plan)

            if failed:
                for node_id in group:
                    if ne_records[node_id].status == NodeExecutionStatus.PENDING.value:
                        ne_records[node_id].status = NodeExecutionStatus.SKIPPED.value
                self.db.commit()
                continue

            if cancel_set:
                self._mark_pending_cancelled(ne_records, cancel_set)
                self.db.commit()

            # A node still RUNNING here is being executed by another worker (concurrent
            # dispatch / un-reset orphan). We must not skip past it to run dependents with
            # missing inputs, nor finalize the run while it is in flight.
            running_elsewhere = [
                node_id for node_id in group if ne_records[node_id].status == NodeExecutionStatus.RUNNING.value and node_id not in cancel_set
            ]
            if running_elsewhere:
                in_flight = True
                logger.warning(
                    "Run %s: node(s) %s already RUNNING (owned by another worker); deferring to owner",
                    run.id,
                    running_elsewhere,
                )
                break

            runnable = [node_id for node_id in group if ne_records[node_id].status == NodeExecutionStatus.PENDING.value and node_id not in cancel_set]
            if not runnable:
                if cancel_set:
                    cancelled = True
                continue

            tasks = []
            for node_id in runnable:
                tasks.append(
                    self._execute_node(
                        ctx=ctx,
                        run=run,
                        definition=definition,
                        execution_plan=execution_plan,
                        node_def=node_map[node_id],
                        ne=ne_records[node_id],
                        incoming_edges=edge_map.get(node_id, []),
                        outputs=outputs,
                    )
                )

            results = await asyncio.gather(*tasks, return_exceptions=True)

            for node_id, result in zip(runnable, results, strict=False):
                # Clear the live progress key on any terminal outcome so stale
                # counters do not linger for nodes that failed mid-loop or never
                # called RecordProgress.finish().
                clear_node_progress(run.id, node_id)
                if isinstance(result, RunCancelled):
                    cancelled = True
                elif isinstance(result, Exception):
                    ne = ne_records[node_id]
                    ne.status = NodeExecutionStatus.FAILED.value
                    ne.error_message = str(result)
                    ne.finished_at = datetime.now(UTC)
                    failed = True
                    logger.error("Node %s failed: %s", node_id, result)
                else:
                    outputs[node_id] = result or {}

            self.db.commit()

        if in_flight:
            # Another worker owns an in-flight node; leave run RUNNING so the owning
            # executor (or reconcile) finalizes it. Do not mark success/finished here.
            self.db.commit()
            return

        if failed:
            run.status = RunStatus.FAILED.value
        elif cancelled or run.cancel_from_node_id:
            run.status = RunStatus.CANCELLED.value
        else:
            run.status = RunStatus.SUCCESS.value
        run.finished_at = datetime.now(UTC)
        self.db.commit()
        log_run_finished(run.status)

    def _heartbeat_worker(self, run_id: str, stop_event: threading.Event) -> None:
        """Refresh ``heartbeat_at`` from an independent thread + DB session.

        A node whose ``execute`` does blocking synchronous work (e.g. large DB
        reads / per-record upsert loops) starves the event loop, so the in-loop
        refresh in :meth:`_await_node_execute` never runs and reconcile would
        wrongly recreate the Job as "wedged". This thread keeps the heartbeat
        fresh regardless of whether the node yields to the loop.
        """
        interval = max(1.0, get_settings().WORKER_HEARTBEAT_INTERVAL_SECONDS / 2)
        ticks = 0
        while not stop_event.is_set():
            try:
                with get_db_session() as db:
                    db.query(Run).filter(Run.id == run_id).update(
                        {Run.heartbeat_at: datetime.now(UTC)},
                        synchronize_session=False,
                    )
                    db.commit()
                ticks += 1
            except Exception:
                logger.warning("Background heartbeat refresh failed for run %s", run_id, exc_info=True)
            stop_event.wait(interval)
        logger.info("Heartbeat thread for run %s stopped after %d refresh(es)", run_id, ticks)

    async def _await_node_execute(
        self,
        node_instance: Any,
        ctx: RunContext,
        inputs: dict[str, Any],
        run: Run,
        node_id: str,
    ) -> dict[str, Any]:
        stop_heartbeat = threading.Event()
        heartbeat_thread = threading.Thread(
            target=self._heartbeat_worker,
            args=(run.id, stop_heartbeat),
            name=f"dc-hb-{run.id[:8]}",
            daemon=True,
        )
        heartbeat_thread.start()
        try:
            task = asyncio.create_task(node_instance.execute(ctx, inputs))
            while not task.done():
                done, _ = await asyncio.wait({task}, timeout=0.5, return_when=asyncio.FIRST_COMPLETED)
                self._maybe_refresh_heartbeat(run)
                if not done and is_node_cancel_requested(run.id, node_id):
                    task.cancel()
                    raise RunCancelled()
            return task.result()
        finally:
            stop_heartbeat.set()
            heartbeat_thread.join(timeout=2.0)
            # Keep the in-process throttle coherent so the next yielding refresh
            # does not immediately re-commit through self.db.
            self._last_heartbeat_at = time.monotonic()

    async def _execute_node(
        self,
        ctx: RunContext,
        run: Run,
        definition: PipelineDefinition,
        execution_plan: list[str],
        node_def: NodeDefinition,
        ne: NodeExecution,
        incoming_edges: list[EdgeDefinition],
        outputs: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        with node_log_scope(node_def.id):
            self.db.refresh(run)
            if self._is_node_cancelled(run, node_def.id, definition, execution_plan):
                ne.status = NodeExecutionStatus.CANCELLED.value
                ne.finished_at = datetime.now(UTC)
                self.db.commit()
                log_node_finished(node_def.id, 0, ne.status)
                raise RunCancelled()

            ne.status = NodeExecutionStatus.RUNNING.value
            ne.started_at = datetime.now(UTC)
            self.db.commit()
            log_node_started(node_def.id, node_def.type)

            node_cls = self.registry.get(node_def.type)
            if node_cls is None:
                raise ExecutionError(f"Unknown node type: {node_def.type}")

            node_instance = node_cls()
            resolved_params = ctx.resolve_params(node_def.params)
            node_instance.params = resolved_params

            inputs: dict[str, Any] = {}
            for edge in incoming_edges:
                src_output = outputs.get(edge.source, {})
                if edge.output_key:
                    inputs[edge.input_key or edge.output_key] = src_output.get(edge.output_key)
                else:
                    inputs.update(src_output)

            start_ms = time.monotonic_ns() // 1_000_000
            last_error: Exception | None = None
            max_retries = node_def.max_retries
            retry_delay = node_def.retry_delay_seconds
            profile_name = resolve_node_env_name(node_def, definition, run_node_env=ctx.node_env)

            for attempt in range(max_retries + 1):
                self.db.refresh(run)
                if self._is_node_cancelled(run, node_def.id, definition, execution_plan):
                    ne.status = NodeExecutionStatus.CANCELLED.value
                    ne.finished_at = datetime.now(UTC)
                    ne.duration_ms = (time.monotonic_ns() // 1_000_000) - start_ms
                    self.db.commit()
                    log_node_finished(node_def.id, ne.duration_ms, ne.status)
                    raise RunCancelled()
                try:
                    with node_env_scope(profile_name, self.db):
                        result = await self._await_node_execute(
                            node_instance,
                            ctx,
                            inputs,
                            run,
                            node_def.id,
                        )
                    last_error = None
                    break
                except RunCancelled:
                    ne.status = NodeExecutionStatus.CANCELLED.value
                    ne.finished_at = datetime.now(UTC)
                    ne.duration_ms = (time.monotonic_ns() // 1_000_000) - start_ms
                    self.db.commit()
                    log_node_finished(node_def.id, ne.duration_ms, ne.status)
                    raise
                except Exception as e:
                    last_error = e
                    if attempt < max_retries:
                        log_node_retry(
                            node_def.id,
                            attempt + 1,
                            max_retries + 1,
                            str(e),
                            retry_delay,
                        )
                        logger.warning(
                            "Node %s attempt %d/%d failed: %s. Retrying in %.1fs...",
                            node_def.id,
                            attempt + 1,
                            max_retries + 1,
                            e,
                            retry_delay,
                        )
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2

            if last_error is not None:
                ne.status = NodeExecutionStatus.FAILED.value
                ne.error_message = str(last_error)
                ne.finished_at = datetime.now(UTC)
                ne.duration_ms = (time.monotonic_ns() // 1_000_000) - start_ms
                self.db.commit()
                log_node_finished(node_def.id, ne.duration_ms, ne.status)
                raise last_error

            self.db.refresh(run)
            if self._is_node_cancelled(run, node_def.id, definition, execution_plan):
                ne.status = NodeExecutionStatus.CANCELLED.value
                ne.finished_at = datetime.now(UTC)
                ne.duration_ms = (time.monotonic_ns() // 1_000_000) - start_ms
                self.db.commit()
                log_node_finished(node_def.id, ne.duration_ms, ne.status)
                raise RunCancelled()

            ne.duration_ms = (time.monotonic_ns() // 1_000_000) - start_ms
            ne.status = NodeExecutionStatus.SUCCESS.value
            ne.finished_at = datetime.now(UTC)

            if node_def.materialize and result:
                artifact_path = self.materializer.write(
                    pipeline_id=ctx.pipeline_id,
                    run_id=ctx.run_id,
                    node_id=node_def.id,
                    data=result,
                )
                ne.artifact_path = artifact_path

            self._cache_node_output(ctx, node_def.id, result or {})
            self.db.commit()
            log_node_finished(node_def.id, ne.duration_ms, ne.status)
            return result or {}

    def _load_definition(self, pipeline: Pipeline) -> PipelineDefinition:
        raw = pipeline.definition
        nodes = [
            NodeDefinition(
                id=n["id"],
                type=n["type"],
                params=n.get("params", {}),
                materialize=n.get("materialize", False),
                max_retries=n.get("max_retries", 0),
                retry_delay_seconds=n.get("retry_delay_seconds", 5.0),
                node_env=n.get("node_env"),
            )
            for n in raw.get("nodes", [])
        ]
        edges = [
            EdgeDefinition(**{"from": e["from"], "to": e["to"], "output_key": e.get("output_key"), "input_key": e.get("input_key")})
            for e in raw.get("edges", [])
        ]
        return PipelineDefinition(
            name=pipeline.name,
            description=pipeline.description,
            schedule=pipeline.schedule_cron,
            default_node_env=raw.get("default_node_env"),
            nodes=nodes,
            edges=edges,
        )
