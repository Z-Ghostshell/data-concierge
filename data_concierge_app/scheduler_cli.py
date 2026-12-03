import asyncio
import logging
import signal

import click


@click.group(invoke_without_command=True)
@click.pass_context
def scheduler(ctx: click.Context) -> None:
    """Pipeline scheduler commands."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@scheduler.command("start")
@click.option("--interval", default=60, type=int, help="Check interval in seconds")
@click.option("--verbose", is_flag=True, default=False, help="Verbose logging")
def start_scheduler(interval: int, verbose: bool) -> None:
    """Start the in-process pipeline scheduler."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s %(name)s %(message)s")

    from data_concierge_app.database.connection import get_db_session
    from data_concierge_app.engine.reconcile import prepare_worker_runs_for_resume
    from data_concierge_app.engine.scheduler import Scheduler
    from data_concierge_app.engine.worker_id import get_worker_id

    sched = Scheduler(check_interval_seconds=interval)
    click.echo(f"Starting scheduler (check every {interval}s)...")

    async def _run() -> None:
        loop = asyncio.get_running_loop()
        stop_event = asyncio.Event()

        def _handle_sigterm() -> None:
            sched.stop()
            stop_event.set()

        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(sig, _handle_sigterm)
            except NotImplementedError:
                signal.signal(sig, lambda _s, _f: _handle_sigterm())

        task = asyncio.create_task(sched.start())
        await stop_event.wait()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        sched.stop()
        click.echo("\nScheduler stopped")
    finally:
        with get_db_session() as db:
            prepare_worker_runs_for_resume(db, get_worker_id())
