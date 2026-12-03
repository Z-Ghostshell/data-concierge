from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any

import pytest
from sqlalchemy.orm import Session

from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run_log_line import RunLogLine
from data_concierge_app.engine.context import RunContext
from data_concierge_app.engine.executor import Executor
from data_concierge_app.nodes.base import BaseNode


class _NoopLogNode(BaseNode):
    node_type = "test.noop_log"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        logging.getLogger("data_concierge_app.test.noop").info("noop node executed")
        return {}


@pytest.fixture
def executor_log_db(run_log_db: Session, monkeypatch: pytest.MonkeyPatch) -> Session:
    pipeline = Pipeline(
        id="pipe-1",
        name="log-test-pipeline",
        definition={
            "nodes": [{"id": "noop", "type": "test.noop_log"}],
            "edges": [],
        },
    )
    run_log_db.add(pipeline)
    run_log_db.commit()

    @contextmanager
    def override_session():
        yield run_log_db

    monkeypatch.setattr("data_concierge_app.run_logging.handler.get_db_session", override_session)
    return run_log_db


@pytest.mark.asyncio
async def test_executor_emits_lifecycle_logs(executor_log_db: Session) -> None:
    executor = Executor(executor_log_db)
    pipeline = executor_log_db.query(Pipeline).filter(Pipeline.id == "pipe-1").one()
    run = executor.create_run(pipeline)
    executor_log_db.commit()

    await executor.execute_run(run)

    lines = executor_log_db.query(RunLogLine).filter(RunLogLine.run_id == run.id).order_by(RunLogLine.id).all()
    messages = [line.message for line in lines]
    assert any("Run started for pipeline log-test-pipeline" in msg for msg in messages)
    assert any("Node noop (test.noop_log) started" in msg for msg in messages)
    assert any("noop node executed" in msg for msg in messages)
    assert any("Node noop finished with status success" in msg for msg in messages)
    assert any("Run finished with status success" in msg for msg in messages)
