from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from kubernetes import client

from data_concierge_app._vendor.kube_worker.config import KubeWorkerConfig

# Durable workers use backoffLimit=0. Cluster autoscaler / Karpenter treat a Job
# pod as reschedulable, so scale-down eviction is a hard attempt failure rather
# than a restart. Default these on the Pod when backoff_limit is 0. Callers may
# override via extra_pod_annotations.
NON_EVICTABLE_POD_ANNOTATIONS: dict[str, str] = {
    "cluster-autoscaler.kubernetes.io/safe-to-evict": "false",
    "karpenter.sh/do-not-disrupt": "true",
}


@dataclass(frozen=True)
class JobIdentity:
    resource_id: str
    name_prefix: str
    component: str
    id_label_key: str


@dataclass(frozen=True)
class JobContainerSpec:
    name: str
    command: list[str]
    args: list[str]
    privileged: bool = False
    resources: client.V1ResourceRequirements | None = None


def job_name_for_id(name_prefix: str, resource_id: str) -> str:
    safe = re.sub(r"[^a-z0-9-]", "-", resource_id.lower())
    return f"{name_prefix}-{safe}"[:63].rstrip("-")


def build_job_spec(
    *,
    config: KubeWorkerConfig,
    identity: JobIdentity,
    container: JobContainerSpec,
    env: list[client.V1EnvVar],
    volumes: list[client.V1Volume] | None = None,
    volume_mounts: list[client.V1VolumeMount] | None = None,
    init_containers: list[client.V1Container] | None = None,
    env_from: list[client.V1EnvFromSource] | None = None,
    node_selector: dict[str, str] | None = None,
    tolerations: list[client.V1Toleration] | None = None,
    termination_grace_period_seconds: int | None = None,
    job_image_fallback_keys: tuple[str, ...] = (),
) -> client.V1Job:
    name = job_name_for_id(identity.name_prefix, identity.resource_id)
    namespace = config.resolved_namespace()
    image = config.resolved_job_image(*job_image_fallback_keys)
    sa = config.service_account.strip() or None

    container_kwargs: dict[str, Any] = {
        "name": container.name,
        "image": image,
        "image_pull_policy": "IfNotPresent",
        "command": container.command,
        "args": container.args,
        "env": env,
        "volume_mounts": volume_mounts or None,
        "resources": container.resources,
    }
    if env_from:
        container_kwargs["env_from"] = env_from
    if container.privileged:
        container_kwargs["security_context"] = client.V1SecurityContext(
            privileged=True,
            capabilities=client.V1Capabilities(add=["SYS_ADMIN"]),
        )

    pod_spec_kwargs: dict[str, Any] = {
        "restart_policy": "Never",
        "containers": [client.V1Container(**container_kwargs)],
    }
    if init_containers:
        pod_spec_kwargs["init_containers"] = init_containers
    if volumes:
        pod_spec_kwargs["volumes"] = volumes
    if sa:
        pod_spec_kwargs["service_account_name"] = sa
    if node_selector:
        pod_spec_kwargs["node_selector"] = node_selector
    if tolerations:
        pod_spec_kwargs["tolerations"] = tolerations
    if termination_grace_period_seconds is not None:
        pod_spec_kwargs["termination_grace_period_seconds"] = termination_grace_period_seconds
    pull_secret = config.image_pull_secret.strip()
    if pull_secret:
        pod_spec_kwargs["image_pull_secrets"] = [client.V1LocalObjectReference(name=pull_secret)]

    labels = {
        "app.kubernetes.io/component": identity.component,
        identity.id_label_key: identity.resource_id,
    }
    if config.extra_pod_labels:
        labels.update({k: v for k, v in config.extra_pod_labels.items() if k and v is not None})

    annotations = {k: v for k, v in (config.extra_pod_annotations or {}).items() if k and v is not None}
    if config.backoff_limit == 0:
        for key, value in NON_EVICTABLE_POD_ANNOTATIONS.items():
            annotations.setdefault(key, value)

    return client.V1Job(
        api_version="batch/v1",
        kind="Job",
        metadata=client.V1ObjectMeta(name=name, namespace=namespace, labels=labels),
        spec=client.V1JobSpec(
            backoff_limit=config.backoff_limit,
            ttl_seconds_after_finished=config.ttl_seconds_after_finished,
            active_deadline_seconds=config.active_deadline_seconds,
            template=client.V1PodTemplateSpec(
                metadata=client.V1ObjectMeta(labels=labels, annotations=annotations or None),
                spec=client.V1PodSpec(**pod_spec_kwargs),
            ),
        ),
    )
