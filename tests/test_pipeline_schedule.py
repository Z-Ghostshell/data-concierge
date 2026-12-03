from __future__ import annotations

import pytest
from fastapi import HTTPException

from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.routers.pipelines import (
    _apply_schedule_cron,
    _normalize_schedule_cron,
    _validate_schedule_cron,
)


def test_normalize_schedule_cron() -> None:
    assert _normalize_schedule_cron(None) is None
    assert _normalize_schedule_cron("") is None
    assert _normalize_schedule_cron("   ") is None
    assert _normalize_schedule_cron(" 0 * * * * ") == "0 * * * *"


def test_validate_schedule_cron_accepts_standard() -> None:
    _validate_schedule_cron("0 */6 * * *")


def test_validate_schedule_cron_rejects_invalid() -> None:
    with pytest.raises(HTTPException) as exc:
        _validate_schedule_cron("not a cron")
    assert exc.value.status_code == 422


def test_apply_schedule_cron_updates_definition() -> None:
    pipeline = Pipeline(
        id="p1",
        name="demo",
        description=None,
        definition={"name": "demo", "nodes": [], "edges": []},
        schedule_cron=None,
        enabled=True,
        context_schema=None,
        groups=[],
    )
    _apply_schedule_cron(pipeline, "0 3 * * *")
    assert pipeline.schedule_cron == "0 3 * * *"
    assert pipeline.definition["schedule"] == "0 3 * * *"

    _apply_schedule_cron(pipeline, None)
    assert pipeline.schedule_cron is None
    assert "schedule" not in pipeline.definition
