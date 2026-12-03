from __future__ import annotations

import logging
from contextlib import contextmanager

import pytest
from sqlalchemy.orm import Session

from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.database.models.run_log_line import RunLogLine
from data_concierge_app.run_logging.context import node_id_var, run_id_var
from data_concierge_app.run_logging.handler import RunLogHandler


@pytest.fixture
def seeded_run_log_db(run_log_db: Session) -> Session:
    pipeline = Pipeline(
        id="pipe-1",
        name="test-pipeline",
        definition={"nodes": [{"id": "n1", "type": "test.noop"}], "edges": []},
    )
    run = Run(id="run-1", pipeline_id=pipeline.id, status="running")
    run_log_db.add(pipeline)
    run_log_db.add(run)
    run_log_db.commit()
    return run_log_db


def test_handler_buffers_and_flushes(
    seeded_run_log_db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @contextmanager
    def override_session():
        yield seeded_run_log_db

    monkeypatch.setattr("data_concierge_app.run_logging.handler.get_db_session", override_session)

    handler = RunLogHandler("run-1")
    handler.setFormatter(logging.Formatter("%(message)s"))
    run_token = run_id_var.set("run-1")
    node_token = node_id_var.set("n1")
    try:
        record = logging.LogRecord(
            name="data_concierge_app.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="hello %s",
            args=("world",),
            exc_info=None,
        )
        handler.emit(record)
        assert handler.flush_to_db() == 1
    finally:
        node_id_var.reset(node_token)
        run_id_var.reset(run_token)

    rows = seeded_run_log_db.query(RunLogLine).filter(RunLogLine.run_id == "run-1").all()
    assert len(rows) == 1
    assert rows[0].message == "hello world"
    assert rows[0].node_id == "n1"
    assert rows[0].level == "INFO"
