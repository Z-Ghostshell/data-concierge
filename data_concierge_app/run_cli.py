import asyncio
import json

import click


@click.group(invoke_without_command=True)
@click.pass_context
def run(ctx: click.Context) -> None:
    """Manage pipeline runs."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@run.command("trigger")
@click.argument("pipeline_name")
@click.option("--context", "-c", "ctx_json", default="{}", help="JSON run context")
@click.option("--target-node", "-t", default=None, help="Start from this node (partial run)")
def trigger(pipeline_name: str, ctx_json: str, target_node: str | None) -> None:
    """Trigger a pipeline run."""
    try:
        run_context = json.loads(ctx_json)
    except json.JSONDecodeError as e:
        click.echo(f"Invalid JSON context: {e}", err=True)
        raise SystemExit(1)

    from data_concierge_app.database.connection import get_db_session
    from data_concierge_app.database.models.pipeline import Pipeline
    from data_concierge_app.engine.executor import Executor

    with get_db_session() as db:
        pipeline_model = db.query(Pipeline).filter(Pipeline.name == pipeline_name).first()
        if not pipeline_model:
            click.echo(f"Pipeline '{pipeline_name}' not found.", err=True)
            raise SystemExit(1)

        executor = Executor(db)
        run_model = executor.create_run(pipeline_model, run_context, target_node_id=target_node)
        db.commit()
        click.echo(f"Run created: {run_model.id}")

        click.echo("Executing...")
        asyncio.run(executor.execute_run(run_model))
        db.commit()

        click.echo(f"Run {run_model.id} finished with status: {run_model.status}")


@run.command("trigger-targets")
@click.argument("pipeline_name")
@click.option(
    "--targets-config",
    required=True,
    help="YAML list of verified targets (property, city, state, ...)",
)
@click.option(
    "--limit",
    default=10,
    show_default=True,
    help="Max targets to process; -1 for all (batch mode only)",
)
@click.option("--offset", default=0, show_default=True, help="Start index into targets list (batch mode)")
@click.option(
    "--per-target",
    is_flag=True,
    default=False,
    help="Create one run per target (legacy fan-out) instead of a single batch run",
)
def trigger_targets(
    pipeline_name: str,
    targets_config: str,
    limit: int,
    offset: int,
    per_target: bool,
) -> None:
    """Trigger runs from a YAML list of targets."""
    from data_concierge_app.config_paths import load_verified_targets
    from data_concierge_app.database.connection import get_db_session
    from data_concierge_app.database.enums import RunStatus
    from data_concierge_app.database.models.pipeline import Pipeline
    from data_concierge_app.engine.executor import Executor

    try:
        targets = load_verified_targets(targets_config)
    except (FileNotFoundError, ValueError) as exc:
        click.echo(str(exc), err=True)
        raise SystemExit(1) from exc

    if not targets:
        click.echo("No targets found in config.", err=True)
        raise SystemExit(1)

    if per_target:
        _trigger_targets_per_run(pipeline_name, targets_config, targets)
        return

    resolved_pipeline = pipeline_name

    run_context = {
        "targets_config": targets_config,
        "limit": limit,
        "offset": offset,
    }

    with get_db_session() as db:
        pipeline_model = db.query(Pipeline).filter(Pipeline.name == resolved_pipeline).first()
        if not pipeline_model:
            click.echo(f"Pipeline '{resolved_pipeline}' not found.", err=True)
            raise SystemExit(1)

        executor = Executor(db)
        click.echo(f"Triggering 1 batch run for pipeline {resolved_pipeline!r} ({len(targets)} targets in config, limit={limit}, offset={offset})")
        run_model = executor.create_run(pipeline_model, run_context)
        db.commit()
        click.echo(f"Run created: {run_model.id}")
        click.echo("Executing...")
        asyncio.run(executor.execute_run(run_model))
        db.commit()

        click.echo(f"Run {run_model.id} finished with status: {run_model.status}")
        _print_batch_summary(db, run_model.id)

        if run_model.status == RunStatus.FAILED.value:
            raise SystemExit(1)


def _trigger_targets_per_run(pipeline_name: str, targets_config: str, targets: list[dict]) -> None:
    from data_concierge_app.config_paths import target_to_run_context
    from data_concierge_app.database.connection import get_db_session
    from data_concierge_app.database.enums import RunStatus
    from data_concierge_app.database.models.pipeline import Pipeline
    from data_concierge_app.engine.executor import Executor

    click.echo(f"Triggering {len(targets)} run(s) for pipeline {pipeline_name!r} (per-target mode)")

    results: list[tuple[str, str, str]] = []
    with get_db_session() as db:
        pipeline_model = db.query(Pipeline).filter(Pipeline.name == pipeline_name).first()
        if not pipeline_model:
            click.echo(f"Pipeline '{pipeline_name}' not found.", err=True)
            raise SystemExit(1)

        executor = Executor(db)
        for i, target in enumerate(targets, start=1):
            try:
                run_context = target_to_run_context(target)
            except ValueError as exc:
                click.echo(f"  [{i}/{len(targets)}] skip: {exc}", err=True)
                results.append(("skipped", str(target.get("property", "?")), str(exc)))
                continue

            label = run_context["property"]
            click.echo(f"  [{i}/{len(targets)}] {label} ...")
            run_model = executor.create_run(pipeline_model, run_context)
            db.commit()
            asyncio.run(executor.execute_run(run_model))
            db.commit()
            results.append((run_model.status, label, str(run_model.id)))
            click.echo(f"           -> {run_model.status} ({run_model.id})")

    succeeded = sum(1 for status, _, _ in results if status == RunStatus.SUCCESS.value)
    failed = sum(1 for status, _, _ in results if status == RunStatus.FAILED.value)
    click.echo(f"Done: {succeeded} succeeded, {failed} failed, {len(results) - succeeded - failed} other")
    if failed:
        raise SystemExit(1)


def _print_batch_summary(db, run_id: str) -> None:
    from data_concierge_app.database.models.run import Run
    from data_concierge_app.engine.materializer import Materializer

    run_model = db.query(Run).filter(Run.id == run_id).first()
    if not run_model:
        return

    batch_ne = next((ne for ne in run_model.node_executions if ne.node_id == "ingest_batch"), None)
    if batch_ne is None or not batch_ne.artifact_path:
        return

    try:
        data = Materializer().read(batch_ne.artifact_path)
    except Exception:
        return

    summary = data.get("summary")
    if not isinstance(summary, dict):
        return

    click.echo(
        "Summary: "
        f"total_in_config={summary.get('total_in_config')} "
        f"processed={summary.get('processed')} "
        f"succeeded={summary.get('succeeded')} "
        f"persisted={summary.get('persisted')} "
        f"already_exists={summary.get('already_exists')} "
        f"failed={summary.get('failed')} "
        f"skipped={summary.get('skipped')}"
    )
    failures = summary.get("failures") or []
    ingest_failures = [f for f in failures if isinstance(f, dict) and f.get("phase") == "ingest"]
    if ingest_failures:
        click.echo("Failures:")
        for item in ingest_failures[:20]:
            click.echo(f"  - {item.get('property')} ({item.get('city')}, {item.get('state')}): {item.get('error')}")
        if len(ingest_failures) > 20:
            click.echo(f"  ... and {len(ingest_failures) - 20} more")


@run.command("execute")
@click.argument("run_id")
def execute(run_id: str) -> None:
    """Execute an existing run (kube worker Job entrypoint)."""
    from data_concierge_app.database.connection import get_db_session
    from data_concierge_app.database.models.run import Run
    from data_concierge_app.engine.dispatcher import execute_run_background

    with get_db_session() as db:
        run_model = db.query(Run).filter(Run.id == run_id).first()
        if not run_model:
            click.echo(f"Run '{run_id}' not found.", err=True)
            raise SystemExit(1)

    click.echo(f"Executing run {run_id}...")
    execute_run_background(run_id)

    with get_db_session() as db:
        run_model = db.query(Run).filter(Run.id == run_id).first()
        if run_model:
            click.echo(f"Run {run_id} finished with status: {run_model.status}")


@run.command("status")
@click.argument("run_id")
def status(run_id: str) -> None:
    """Show status of a run."""
    from data_concierge_app.database.connection import get_db_session
    from data_concierge_app.database.models.run import Run

    with get_db_session() as db:
        run_model = db.query(Run).filter(Run.id == run_id).first()
        if not run_model:
            click.echo(f"Run '{run_id}' not found.", err=True)
            raise SystemExit(1)

        click.echo(f"Run {run_model.id}:")
        click.echo(f"  Pipeline: {run_model.pipeline_id}")
        click.echo(f"  Status: {run_model.status}")
        click.echo(f"  Started: {run_model.started_at}")
        click.echo(f"  Finished: {run_model.finished_at}")

        for ne in run_model.node_executions:
            duration = f"{ne.duration_ms}ms" if ne.duration_ms else "-"
            click.echo(f"  [{ne.status:<8}] {ne.node_id:<30} {duration}")
            if ne.error_message:
                click.echo(f"             Error: {ne.error_message}")
