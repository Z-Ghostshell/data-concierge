"""Shared Kubernetes Job scheduling for kube worker mode."""

__version__ = "0.1.0"

from data_concierge_app._vendor.kube_worker.client import KubeJobClient, core_api, load_kube_config
from data_concierge_app._vendor.kube_worker.config import KubeWorkerConfig
from data_concierge_app._vendor.kube_worker.env import DEFAULT_SKIP_ENV_KEYS, DEFAULT_SKIP_ENV_PREFIXES, clone_container_env, settings_fields_to_env
from data_concierge_app._vendor.kube_worker.errors import KubeJobError
from data_concierge_app._vendor.kube_worker.jobs import (
    NON_EVICTABLE_POD_ANNOTATIONS,
    JobContainerSpec,
    JobIdentity,
    build_job_spec,
    job_name_for_id,
)
from data_concierge_app._vendor.kube_worker.state import (
    TERMINAL_STATUSES,
    NullWorkerStore,
    ProgressReporter,
    ProgressSnapshot,
    RedisWorkerStore,
    create_worker_store,
)
from data_concierge_app._vendor.kube_worker.status import job_is_active, job_is_complete, job_is_failed
from data_concierge_app._vendor.kube_worker.volumes import (
    ConfigAssetsInit,
    ConfigMapVolumeMount,
    FuseDeviceMount,
    PvcVolumeMount,
    build_pod_volumes,
)

__all__ = [
    "ConfigAssetsInit",
    "ConfigMapVolumeMount",
    "DEFAULT_SKIP_ENV_KEYS",
    "DEFAULT_SKIP_ENV_PREFIXES",
    "FuseDeviceMount",
    "JobContainerSpec",
    "JobIdentity",
    "NON_EVICTABLE_POD_ANNOTATIONS",
    "KubeJobClient",
    "KubeJobError",
    "KubeWorkerConfig",
    "NullWorkerStore",
    "ProgressReporter",
    "ProgressSnapshot",
    "PvcVolumeMount",
    "RedisWorkerStore",
    "TERMINAL_STATUSES",
    "build_job_spec",
    "build_pod_volumes",
    "clone_container_env",
    "core_api",
    "create_worker_store",
    "settings_fields_to_env",
    "job_is_active",
    "job_is_complete",
    "job_is_failed",
    "job_name_for_id",
    "load_kube_config",
]
