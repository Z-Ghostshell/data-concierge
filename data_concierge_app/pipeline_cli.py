from pathlib import Path

import click

from data_concierge_app.pipeline_load import _read_definitions, collect_yaml_paths, load_yaml_paths


@click.group(invoke_without_command=True)
@click.pass_context
def pipeline(ctx: click.Context) -> None:
    """Manage pipeline definitions."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@pipeline.command("validate")
@click.argument("path", type=click.Path(exists=True))
def validate(path: str) -> None:
    """Validate a pipeline YAML definition."""
    definitions, errors, _injections = _read_definitions(Path(path))
    if errors:
        for e in errors:
            click.echo(f"  ERROR: {e}", err=True)
        raise SystemExit(1)

    for definition in definitions:
        click.echo(f"Pipeline '{definition.name}' is valid.")
        click.echo(f"  Nodes: {len(definition.nodes)}")
        click.echo(f"  Edges: {len(definition.edges)}")
        if definition.schedule:
            click.echo(f"  Schedule: {definition.schedule}")


@pipeline.command("load")
@click.argument("path", type=click.Path(exists=True, file_okay=True, dir_okay=True))
@click.option(
    "--update",
    "-u",
    is_flag=True,
    help="Replace an existing pipeline with the same name (default: fail if it exists).",
)
@click.option(
    "--confirm",
    is_flag=True,
    help="When PATH is a directory, load every YAML without prompting (default: confirm each file).",
)
def load(path: str, update: bool, confirm: bool) -> None:
    """Load pipeline YAML file(s) into the database.

    PATH may be a single .yaml file or a directory tree of .yaml / .yml files.
    For a directory, each file is prompted unless --confirm is set.
    """
    root = Path(path)
    yaml_paths = collect_yaml_paths(root)

    if len(yaml_paths) == 1 and root.is_file():
        from data_concierge_app.database.connection import get_db_session
        from data_concierge_app.pipeline_load import load_yaml_file

        with get_db_session() as db:
            result = load_yaml_file(db, yaml_paths[0], update=update, confirm=True)
            if result in (None, "skipped"):
                raise SystemExit(1)
        return

    if len(yaml_paths) > 1 or root.is_dir():
        click.echo(f"Found {len(yaml_paths)} pipeline file(s) in {root}")
        if not confirm:
            click.echo("Confirm each file (or pass --confirm to load all without prompting).")

    code = load_yaml_paths(yaml_paths, update=update, confirm=confirm)
    raise SystemExit(code)


@pipeline.command("list")
def list_pipelines() -> None:
    """List all pipelines in the database."""
    from data_concierge_app.database.connection import get_db_session
    from data_concierge_app.database.models.pipeline import Pipeline

    with get_db_session() as db:
        pipelines = db.query(Pipeline).order_by(Pipeline.created_at.desc()).all()
        if not pipelines:
            click.echo("No pipelines found.")
            return
        for p in pipelines:
            status = "enabled" if p.enabled else "disabled"
            schedule = p.schedule_cron or "manual"
            click.echo(f"  {p.id}  {p.name:<30}  {status:<10}  {schedule}")
