from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from kubernetes import client
from sqlalchemy.orm import Session

from data_concierge_app.database.enums import NodeExecutionStatus, RunStatus, WorkerMode
from data_concierge_app.database.models.node_execution import NodeExecution
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.dispatcher import KubeDispatcher, KubeDispatchError, _dispatch_kube_run
from data_concierge_app.engine.kube_jobs import KubeJobError, build_job_spec, job_name_for_run
from data_concierge_app.engine.reconcile import reconcile_kube_runs, reset_run_for_resume
from data_concierge_app.settings import get_settings


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_job_name_for_run_uses_full_id() -> None:
    run_id = "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
    assert job_name_for_run(run_id) == f"dc-run-{run_id}"


def test_build_job_spec_sets_in_node_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.KUBE.value)
    monkeypatch.setenv("WORKER_KUBE_JOB_IMAGE", "example.com/dc:latest")
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
    get_settings.cache_clear()

    settings = get_settings()
    job = build_job_spec("run-123", settings)
    container = job.spec.template.spec.containers[0]

    assert container.command == ["data-concierge"]
    assert container.args == ["run", "execute", "run-123"]
    env = {item.name: item.value for item in container.env}
    assert env["WORKER_MODE"] == WorkerMode.IN_NODE.value
    assert job.spec.backoff_limit == 0
    assert container.resources is None
    assert job.spec.template.metadata.annotations["cluster-autoscaler.kubernetes.io/safe-to-evict"] == "false"
    assert job.spec.template.metadata.annotations["karpenter.sh/do-not-disrupt"] == "true"


def test_build_job_spec_applies_helm_job_resources(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.KUBE.value)
    monkeypatch.setenv("WORKER_KUBE_JOB_IMAGE", "example.com/dc:latest")
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
    monkeypatch.setenv(
        "WORKER_KUBE_JOB_RESOURCES",
        '{"requests":{"cpu":"500m","memory":"1Gi"},"limits":{"cpu":"2","memory":"8Gi"}}',
    )
    get_settings.cache_clear()

    job = build_job_spec("run-123", get_settings())
    resources = job.spec.template.spec.containers[0].resources

    assert resources.requests == {"cpu": "500m", "memory": "1Gi"}
    assert resources.limits == {"cpu": "2", "memory": "8Gi"}


def test_build_job_spec_rejects_invalid_job_resources(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.KUBE.value)
    monkeypatch.setenv("WORKER_KUBE_JOB_IMAGE", "example.com/dc:latest")
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
    monkeypatch.setenv("WORKER_KUBE_JOB_RESOURCES", "not-json")
    get_settings.cache_clear()

    with pytest.raises(KubeJobError, match="not valid JSON"):
        build_job_spec("run-123", get_settings())


def test_dispatch_kube_run_persists_job_name(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.KUBE.value)
    get_settings.cache_clear()

    pipeline = Pipeline(id="p1", name="pipe", definition={"nodes": [], "edges": []}, enabled=True)
    db_session.add(pipeline)
    run = Run(id="run-kube-1", pipeline_id=pipeline.id, status=RunStatus.PENDING.value)
    db_session.add(run)
    db_session.commit()

    with (
        patch("data_concierge_app.engine.dispatcher.get_db_session") as mock_session,
        patch("data_concierge_app.engine.dispatcher.create_run_job", return_value="dc-run-run-kube-1"),
    ):
        mock_session.return_value.__enter__.return_value = db_session
        _dispatch_kube_run(run.id)

    db_session.refresh(run)
    assert run.kube_job_name == "dc-run-run-kube-1"
    assert run.status == RunStatus.RUNNING.value


def test_kube_dispatcher_raises_on_job_error(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.KUBE.value)
    get_settings.cache_clear()

    pipeline = Pipeline(id="p2", name="pipe2", definition={"nodes": [], "edges": []}, enabled=True)
    db_session.add(pipeline)
    run = Run(id="run-kube-2", pipeline_id=pipeline.id, status=RunStatus.PENDING.value)
    db_session.add(run)
    db_session.commit()

    with (
        patch("data_concierge_app.engine.dispatcher.get_db_session") as mock_session,
        patch(
            "data_concierge_app.engine.dispatcher.create_run_job",
            side_effect=__import__("data_concierge_app.engine.kube_jobs", fromlist=["KubeJobError"]).KubeJobError("boom"),
        ),
    ):
        mock_session.return_value.__enter__.return_value = db_session
        with pytest.raises(KubeDispatchError, match="boom"):
            KubeDispatcher().dispatch(run.id)


def _make_running_kube_run(
    db: Session,
    *,
    run_id: str = "run-rec-1",
    job_name: str = "dc-run-run-rec-1",
    heartbeat_at: datetime | None = None,
) -> Run:
    pipeline = Pipeline(id="p-rec", name="pipe-rec", definition={"nodes": [], "edges": []}, enabled=True)
    db.add(pipeline)
    run = Run(
        id=run_id,
        pipeline_id=pipeline.id,
        status=RunStatus.RUNNING.value,
        kube_job_name=job_name,
        heartbeat_at=heartbeat_at or datetime.now(UTC),
    )
    db.add(run)
    db.add(
        NodeExecution(
            id="ne-rec",
            run_id=run.id,
            node_id="step_a",
            node_type="noop",
            status=NodeExecutionStatus.RUNNING.value,
        )
    )
    db.commit()
    return run


def test_reconcile_kube_runs_recreate_missing_job(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.KUBE.value)
    get_settings.cache_clear()
    run = _make_running_kube_run(db_session)

    with (
        patch("data_concierge_app.engine.reconcile.read_job_status", return_value=None),
        patch("data_concierge_app.engine.reconcile._dispatch_kube_run") as mock_dispatch,
        patch("data_concierge_app.engine.reconcile.get_db_session") as mock_session,
    ):
        mock_session.return_value.__enter__.return_value = db_session
        reconcile_kube_runs()

    db_session.refresh(run)
    assert run.node_executions[0].status == NodeExecutionStatus.PENDING.value
    mock_dispatch.assert_called_once_with(run.id, recreate=True)


def test_reconcile_kube_runs_marks_failed_job(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.KUBE.value)
    get_settings.cache_clear()
    run = _make_running_kube_run(db_session, run_id="run-fail")

    failed_job = client.V1Job(status=client.V1JobStatus(failed=1))
    with (
        patch("data_concierge_app.engine.reconcile.read_job_status", return_value=failed_job),
        patch("data_concierge_app.engine.reconcile.job_is_failed", return_value=True),
        patch("data_concierge_app.engine.reconcile.get_db_session") as mock_session,
    ):
        mock_session.return_value.__enter__.return_value = db_session
        reconcile_kube_runs()

    db_session.refresh(run)
    assert run.status == RunStatus.FAILED.value
    assert run.kube_job_name is None


def test_reset_run_for_resume_flips_running_nodes(db_session: Session) -> None:
    run = _make_running_kube_run(db_session, run_id="run-reset")
    reset_run_for_resume(run)
    assert run.node_executions[0].status == NodeExecutionStatus.PENDING.value
    assert run.heartbeat_at is None


def test_reconcile_kube_runs_wedged_active_job(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_MODE", WorkerMode.KUBE.value)
    monkeypatch.setenv("WORKER_STALE_AFTER_SECONDS", "60")
    get_settings.cache_clear()

    stale = datetime.now(UTC) - timedelta(seconds=120)
    run = _make_running_kube_run(db_session, run_id="run-wedge", heartbeat_at=stale)
    active_job = client.V1Job(status=client.V1JobStatus(active=1))

    with (
        patch("data_concierge_app.engine.reconcile.read_job_status", return_value=active_job),
        patch("data_concierge_app.engine.reconcile.job_is_failed", return_value=False),
        patch("data_concierge_app.engine.reconcile.job_is_complete", return_value=False),
        patch("data_concierge_app.engine.reconcile.job_is_active", return_value=True),
        patch("data_concierge_app.engine.reconcile.delete_job") as mock_delete,
        patch("data_concierge_app.engine.reconcile._dispatch_kube_run") as mock_dispatch,
        patch("data_concierge_app.engine.reconcile.get_db_session") as mock_session,
    ):
        mock_session.return_value.__enter__.return_value = db_session
        reconcile_kube_runs()

    mock_delete.assert_called_once()
    mock_dispatch.assert_called_once_with(run.id, recreate=True)
