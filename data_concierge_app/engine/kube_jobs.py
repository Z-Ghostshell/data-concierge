"""Kubernetes Job helpers for data-concierge kube worker mode."""

from __future__ import annotations

import json

from kubernetes import client

from data_concierge_app._vendor.kube_worker import (
    ConfigAssetsInit,
    JobContainerSpec,
    JobIdentity,
    KubeJobClient,
    KubeJobError,
    KubeWorkerConfig,
    PvcVolumeMount,
    build_pod_volumes,
    clone_container_env,
    job_name_for_id,
    settings_fields_to_env,
)
from data_concierge_app._vendor.kube_worker import (
    build_job_spec as build_kube_job_spec,
)
from data_concierge_app.database.enums import RunStatus, WorkerMode
from data_concierge_app.database.models.run import Run
from data_concierge_app.settings import Settings, get_settings

_client = KubeJobClient()

_TERMINAL_RUN_STATUSES = frozenset(
    {
        RunStatus.SUCCESS.value,
        RunStatus.FAILED.value,
        RunStatus.CANCELLED.value,
    }
)


def job_name_for_run(run_id: str) -> str:
    return job_name_for_id("dc-run", run_id)


def _worker_config(settings: Settings | None = None) -> KubeWorkerConfig:
    settings = settings or get_settings()
    return KubeWorkerConfig(
        namespace=settings.WORKER_KUBE_NAMESPACE,
        job_image=settings.WORKER_KUBE_JOB_IMAGE,
        service_account=settings.WORKER_KUBE_SERVICE_ACCOUNT,
        ttl_seconds_after_finished=settings.WORKER_KUBE_TTL_SECONDS,
        backoff_limit=settings.WORKER_KUBE_BACKOFF_LIMIT,
        active_deadline_seconds=settings.WORKER_KUBE_ACTIVE_DEADLINE_SECONDS,
        image_pull_secret=settings.WORKER_KUBE_IMAGE_PULL_SECRET,
    )


def _job_volumes(settings: Settings) -> tuple[list[client.V1Volume], list[client.V1VolumeMount], list[client.V1Container]]:
    pvc_mounts: list[PvcVolumeMount] = []
    claim = settings.WORKER_KUBE_ARTIFACTS_CLAIM.strip()
    if claim:
        pvc_mounts.append(
            PvcVolumeMount(
                volume_name="artifacts",
                claim_name=claim,
                mount_path=settings.ARTIFACT_LOCAL_ROOT,
            )
        )

    config_assets = None
    config_image = settings.WORKER_KUBE_CONFIG_ASSETS_IMAGE.strip()
    if config_image:
        config_assets = ConfigAssetsInit(
            image=config_image,
            mount_path=settings.WORKER_KUBE_CONFIG_ASSETS_MOUNT_PATH,
            init_mount_path="/out/config",
            copy_script="set -eu; cp -a /data/config/. /out/config/",
            volume_name="dc-config",
            init_container_name="dc-config-assets-init",
        )

    return build_pod_volumes(pvc_mounts=pvc_mounts or None, config_assets=config_assets)


def _string_resource_map(value: object, *, field: str) -> dict[str, str] | None:
    if value in (None, "", {}):
        return None
    if not isinstance(value, dict):
        raise KubeJobError(f"WORKER_KUBE_JOB_RESOURCES.{field} must be a JSON object")
    mapped = {str(key): str(item) for key, item in value.items() if key and item is not None}
    return mapped or None


def job_resource_requirements(raw: str) -> client.V1ResourceRequirements | None:
    """Parse Helm/JSON resource requests and limits for a dc-run Job container."""
    text = raw.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise KubeJobError(f"WORKER_KUBE_JOB_RESOURCES is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise KubeJobError("WORKER_KUBE_JOB_RESOURCES must be a JSON object")
    requests = _string_resource_map(parsed.get("requests"), field="requests")
    limits = _string_resource_map(parsed.get("limits"), field="limits")
    if not requests and not limits:
        return None
    return client.V1ResourceRequirements(requests=requests, limits=limits)


def build_job_spec(run_id: str, settings: Settings | None = None) -> client.V1Job:
    settings = settings or get_settings()
    config = _worker_config(settings)
    volumes, volume_mounts, init_containers = _job_volumes(settings)
    env = clone_container_env(
        fallback_env=settings_fields_to_env(settings),
        worker_mode_value=WorkerMode.IN_NODE.value,
    )
    return build_kube_job_spec(
        config=config,
        identity=JobIdentity(
            resource_id=run_id,
            name_prefix="dc-run",
            component="run-worker",
            id_label_key="data-concierge/run-id",
        ),
        container=JobContainerSpec(
            name="run-worker",
            command=["data-concierge"],
            args=["run", "execute", run_id],
            resources=job_resource_requirements(settings.WORKER_KUBE_JOB_RESOURCES),
        ),
        env=env,
        volumes=volumes,
        volume_mounts=volume_mounts,
        init_containers=init_containers,
        job_image_fallback_keys=("DATA_CONCIERGE_IMAGE",),
    )


def read_job_status(job_name: str, settings: Settings | None = None) -> client.V1Job | None:
    settings = settings or get_settings()
    return _client.read(job_name, _worker_config(settings).resolved_namespace())


def delete_job(job_name: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    _client.delete(job_name, _worker_config(settings).resolved_namespace())


def create_run_job(run: Run, *, recreate: bool = False) -> str:
    """Create a Kubernetes Job for run execution. Returns the Job name."""
    if run.status in _TERMINAL_RUN_STATUSES:
        raise KubeJobError(f"Run {run.id} is already terminal ({run.status})")

    settings = get_settings()
    if settings.WORKER_MODE.strip().lower() != WorkerMode.KUBE.value:
        raise KubeJobError("WORKER_MODE is not kube")

    job = build_job_spec(run.id, settings)
    return _client.create(job, delete_existing=recreate)
