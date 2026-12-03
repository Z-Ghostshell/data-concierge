from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Session

from data_concierge_app.artifacts.purge import purge_old_artifacts
from data_concierge_app.database.enums import NodeExecutionStatus, RunStatus
from data_concierge_app.database.models.node_execution import NodeExecution
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.settings import Settings


def _signal_pipeline_definition() -> dict:
    return {
        "name": "sample_rate_ingest",
        "nodes": [
            {"id": "ingest", "type": "serpapi.sample_rate_batch"},
            {
                "id": "store_rates",
                "type": "sink.signal_upsert",
                "params": {"signal_entity": "sample_rate"},
            },
            {
                "id": "store_bronze",
                "type": "sink.gcs_write",
                "params": {"prefix": "bronze/serpapi/sample_rate/batch"},
            },
        ],
        "edges": [],
    }


def _bronze_only_definition() -> dict:
    return {
        "name": "lighthouse_rate_ingest",
        "nodes": [
            {"id": "fetch", "type": "lighthouse.rate_insight"},
            {
                "id": "store_bronze",
                "type": "sink.gcs_write",
                "params": {"prefix": "bronze/lighthouse/prop1"},
            },
        ],
        "edges": [],
    }


def _seed_run(
    db: Session,
    *,
    run_id: str,
    pipeline_id: str,
    definition: dict,
    status: str,
    finished_at: datetime,
    signal_sink_status: str = NodeExecutionStatus.SUCCESS.value,
) -> Run:
    pipeline = Pipeline(id=pipeline_id, name=definition["name"], definition=definition)
    run = Run(
        id=run_id,
        pipeline_id=pipeline_id,
        status=status,
        finished_at=finished_at,
    )
    db.add(pipeline)
    db.add(run)
    if "sink.signal_upsert" in str(definition):
        db.add(
            NodeExecution(
                id=f"ne-{run_id}-rates",
                run_id=run_id,
                node_id="store_rates",
                node_type="sink.signal_upsert",
                status=signal_sink_status,
            )
        )
    db.commit()
    db.refresh(run)
    return run


@pytest.fixture
def artifact_settings(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    root = tmp_path / "artifacts"
    root.mkdir()
    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(root))
    from data_concierge_app.settings import get_settings

    get_settings.cache_clear()
    settings = get_settings()
    yield settings
    get_settings.cache_clear()


def test_purge_deletes_old_success_signal_run(
    db_session: Session,
    artifact_settings: Settings,
) -> None:
    root = Path(artifact_settings.ARTIFACT_LOCAL_ROOT)
    run_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    pipeline_id = "pipe-signal-1"
    finished = datetime.now(UTC) - timedelta(days=10)
    _seed_run(
        db_session,
        run_id=run_id,
        pipeline_id=pipeline_id,
        definition=_signal_pipeline_definition(),
        status=RunStatus.SUCCESS.value,
        finished_at=finished,
    )

    run_dir = root / pipeline_id / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "ingest.json").write_text("{}")

    bronze_dir = root / "bronze" / "serpapi" / "sample_rate" / "batch"
    bronze_dir.mkdir(parents=True)
    bronze_file = bronze_dir / f"20260101T000000Z_{run_id[:8]}.json"
    bronze_file.write_text(f'{{"run_id": "{run_id}"}}')

    with patch("data_concierge_app.artifacts.cleanup._has_signal_rows", return_value=True):
        report = purge_old_artifacts(db_session, artifact_settings, dry_run=False, limit=10)

    assert report.runs_deleted == 1
    assert report.bytes_freed > 0
    assert not run_dir.exists()
    assert not bronze_file.exists()


def test_purge_skips_recent_success_run(
    db_session: Session,
    artifact_settings: Settings,
) -> None:
    root = Path(artifact_settings.ARTIFACT_LOCAL_ROOT)
    run_id = "bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee"
    pipeline_id = "pipe-signal-2"
    _seed_run(
        db_session,
        run_id=run_id,
        pipeline_id=pipeline_id,
        definition=_signal_pipeline_definition(),
        status=RunStatus.SUCCESS.value,
        finished_at=datetime.now(UTC) - timedelta(days=1),
    )

    run_dir = root / pipeline_id / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "ingest.json").write_text("{}")

    with patch("data_concierge_app.artifacts.cleanup._has_signal_rows", return_value=True):
        report = purge_old_artifacts(db_session, artifact_settings, dry_run=True, limit=10)

    assert report.runs_deleted == 0
    assert report.runs_eligible == 0
    assert run_dir.exists()


def test_purge_skips_when_signal_sink_failed(
    db_session: Session,
    artifact_settings: Settings,
) -> None:
    root = Path(artifact_settings.ARTIFACT_LOCAL_ROOT)
    run_id = "cccccccc-bbbb-cccc-dddd-eeeeeeeeeeee"
    pipeline_id = "pipe-signal-3"
    _seed_run(
        db_session,
        run_id=run_id,
        pipeline_id=pipeline_id,
        definition=_signal_pipeline_definition(),
        status=RunStatus.SUCCESS.value,
        finished_at=datetime.now(UTC) - timedelta(days=10),
        signal_sink_status=NodeExecutionStatus.FAILED.value,
    )

    run_dir = root / pipeline_id / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "ingest.json").write_text("{}")

    report = purge_old_artifacts(db_session, artifact_settings, dry_run=True, limit=10)
    assert report.runs_eligible == 0
    assert run_dir.exists()


def test_dry_run_does_not_delete(
    db_session: Session,
    artifact_settings: Settings,
) -> None:
    root = Path(artifact_settings.ARTIFACT_LOCAL_ROOT)
    run_id = "dddddddd-bbbb-cccc-dddd-eeeeeeeeeeee"
    pipeline_id = "pipe-signal-4"
    _seed_run(
        db_session,
        run_id=run_id,
        pipeline_id=pipeline_id,
        definition=_signal_pipeline_definition(),
        status=RunStatus.SUCCESS.value,
        finished_at=datetime.now(UTC) - timedelta(days=10),
    )

    run_dir = root / pipeline_id / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "ingest.json").write_text("{}")

    with patch("data_concierge_app.artifacts.cleanup._has_signal_rows", return_value=True):
        report = purge_old_artifacts(db_session, artifact_settings, dry_run=True, limit=10)

    assert report.runs_eligible == 1
    assert report.runs_deleted == 0
    assert run_dir.exists()


def test_bronze_only_not_eligible_within_retention(
    db_session: Session,
    artifact_settings: Settings,
) -> None:
    run_id = "eeeeeeee-bbbb-cccc-dddd-eeeeeeeeeeee"
    pipeline_id = "pipe-bronze-1"
    _seed_run(
        db_session,
        run_id=run_id,
        pipeline_id=pipeline_id,
        definition=_bronze_only_definition(),
        status=RunStatus.SUCCESS.value,
        finished_at=datetime.now(UTC) - timedelta(days=10),
    )

    report = purge_old_artifacts(
        db_session,
        artifact_settings,
        dry_run=True,
        limit=10,
        tiers=["bronze_only"],
    )
    assert report.runs_eligible == 0
