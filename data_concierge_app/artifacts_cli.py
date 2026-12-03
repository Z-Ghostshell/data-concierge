"""CLI for artifact storage maintenance."""

import click


@click.group(invoke_without_command=True)
@click.pass_context
def artifacts(ctx: click.Context) -> None:
    """Artifact volume maintenance."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@artifacts.command("purge")
@click.option("--dry-run", is_flag=True, default=False, help="Preview deletions without removing files")
@click.option("--limit", default=50, type=int, show_default=True, help="Max runs per invocation")
@click.option(
    "--tier",
    "tiers",
    multiple=True,
    type=click.Choice(["signal", "failed", "bronze_only", "orphan"]),
    help="Retention tier(s) to apply (default: signal, failed)",
)
def purge_cmd(dry_run: bool, limit: int, tiers: tuple[str, ...]) -> None:
    """Delete old pipeline artifacts after signal data is persisted."""
    if not tiers:
        tiers = ("signal", "failed")
    from data_concierge_app.artifacts.purge import purge_old_artifacts
    from data_concierge_app.database.connection import get_db_session
    from data_concierge_app.settings import get_settings

    settings = get_settings()
    with get_db_session() as db:
        report = purge_old_artifacts(
            db,
            settings,
            dry_run=dry_run,
            limit=limit,
            tiers=list(tiers),  # type: ignore[arg-type]
        )

    mode = "dry-run" if dry_run else "purge"
    click.echo(
        f"{mode}: eligible={report.runs_eligible} deleted={report.runs_deleted} orphans={report.orphans_deleted} bytes_freed={report.bytes_freed}"
    )
    for item in report.items:
        label = item.pipeline_name or item.tier or "orphan"
        click.echo(f"  {item.action}: {label} {item.run_id or ''} ({item.bytes} bytes)")
        if item.skipped_reason:
            click.echo(f"    skip: {item.skipped_reason}")
    for err in report.errors:
        click.echo(f"  error: {err}", err=True)
