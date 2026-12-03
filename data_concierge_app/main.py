import click

from data_concierge_app.artifacts_cli import artifacts
from data_concierge_app.database_cli import database
from data_concierge_app.pipeline_cli import pipeline
from data_concierge_app.run_cli import run
from data_concierge_app.scheduler_cli import scheduler
from data_concierge_app.server import server


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx: click.Context) -> None:
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


cli.add_command(server)
cli.add_command(artifacts)
cli.add_command(database)
cli.add_command(pipeline)
cli.add_command(run)
cli.add_command(scheduler)


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
