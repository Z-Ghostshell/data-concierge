from __future__ import annotations

import os
from dataclasses import dataclass

from data_concierge_app._vendor.kube_worker.errors import KubeJobError


@dataclass(frozen=True)
class KubeWorkerConfig:
    """Kubernetes Job settings (typically from WORKER_KUBE_* env or app settings)."""

    namespace: str = ""
    job_image: str = ""
    service_account: str = ""
    ttl_seconds_after_finished: int = 3600
    backoff_limit: int = 0
    active_deadline_seconds: int | None = 7200
    image_pull_secret: str = ""
    # Extra labels applied to Job + Pod (e.g. azure.workload.identity/use=true).
    extra_pod_labels: dict[str, str] | None = None
    # Extra annotations applied to the Pod template only (CA looks at the Pod).
    extra_pod_annotations: dict[str, str] | None = None

    def resolved_namespace(self) -> str:
        if self.namespace.strip():
            return self.namespace.strip()
        return os.environ.get("WORKER_KUBE_NAMESPACE", "").strip() or "default"

    def resolved_job_image(self, *fallback_env_keys: str) -> str:
        if self.job_image.strip():
            return self.job_image.strip()
        for key in ("WORKER_KUBE_JOB_IMAGE", *fallback_env_keys):
            value = os.environ.get(key, "").strip()
            if value:
                return value
        raise KubeJobError("WORKER_KUBE_JOB_IMAGE is not configured")

    @classmethod
    def from_env(
        cls,
        *,
        job_image_fallback_keys: tuple[str, ...] = (),
        ttl_seconds: int = 3600,
        backoff_limit: int = 0,
        active_deadline_seconds: int | None = 7200,
    ) -> KubeWorkerConfig:
        job_image = os.environ.get("WORKER_KUBE_JOB_IMAGE", "").strip()
        if not job_image:
            for key in job_image_fallback_keys:
                job_image = os.environ.get(key, "").strip()
                if job_image:
                    break
        return cls(
            namespace=os.environ.get("WORKER_KUBE_NAMESPACE", ""),
            job_image=job_image,
            service_account=os.environ.get("WORKER_KUBE_SERVICE_ACCOUNT", ""),
            ttl_seconds_after_finished=int(os.environ.get("WORKER_KUBE_TTL_SECONDS", str(ttl_seconds))),
            backoff_limit=int(os.environ.get("WORKER_KUBE_BACKOFF_LIMIT", str(backoff_limit))),
            active_deadline_seconds=int(os.environ.get("WORKER_KUBE_ACTIVE_DEADLINE_SECONDS", str(active_deadline_seconds or 0))) or None,
            image_pull_secret=os.environ.get("WORKER_KUBE_IMAGE_PULL_SECRET", ""),
        )
