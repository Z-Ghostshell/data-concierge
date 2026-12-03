from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.database.models.run_log_line import RunLogLine
from data_concierge_app.run_logging.purge import purge_old_run_logs


def _seed(run_log_db: Session) -> None:
    pipeline = Pipeline(id="pipe-1", name="p", definition={"nodes": [], "edges": []})
    run = Run(id="run-1", pipeline_id=pipeline.id, status="success")
    run_log_db.add(pipeline)
    run_log_db.add(run)
    run_log_db.add(
        RunLogLine(
            run_id="run-1",
            created_at=datetime.now(UTC) - timedelta(days=40),
            level="INFO",
            logger="test",
            node_id=None,
            message="old",
        )
    )
    run_log_db.add(
        RunLogLine(
            run_id="run-1",
            created_at=datetime.now(UTC),
            level="INFO",
            logger="test",
            node_id=None,
            message="new",
        )
    )
    run_log_db.commit()


def test_purge_old_run_logs(run_log_db: Session) -> None:
    _seed(run_log_db)
    deleted = purge_old_run_logs(run_log_db, 30)
    assert deleted == 1
    remaining = run_log_db.query(RunLogLine).all()
    assert len(remaining) == 1
    assert remaining[0].message == "new"
