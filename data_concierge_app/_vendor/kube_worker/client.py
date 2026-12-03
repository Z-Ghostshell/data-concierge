from __future__ import annotations

import base64
import hashlib
import json
import logging
from collections.abc import Mapping
from functools import lru_cache
from typing import Any

from kubernetes import client, config
from kubernetes.client.rest import ApiException

from data_concierge_app._vendor.kube_worker.errors import KubeJobError

logger = logging.getLogger(__name__)


def load_kube_config() -> None:
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()


@lru_cache(maxsize=1)
def batch_api() -> client.BatchV1Api:
    load_kube_config()
    return client.BatchV1Api()


@lru_cache(maxsize=1)
def core_api() -> client.CoreV1Api:
    load_kube_config()
    return client.CoreV1Api()


class KubeJobClient:
    """Create, read, and delete Batch Jobs in a namespace."""

    def read(self, job_name: str, namespace: str) -> client.V1Job | None:
        try:
            return batch_api().read_namespaced_job(name=job_name, namespace=namespace)
        except ApiException as exc:
            if exc.status == 404:
                return None
            raise KubeJobError(f"Failed to read Job {job_name}: {exc}") from exc

    def delete(self, job_name: str, namespace: str, *, grace_period_seconds: int | None = None) -> None:
        try:
            batch_api().delete_namespaced_job(
                name=job_name,
                namespace=namespace,
                body=client.V1DeleteOptions(
                    propagation_policy="Background",
                    grace_period_seconds=grace_period_seconds,
                ),
            )
        except ApiException as exc:
            if exc.status == 404:
                return
            raise KubeJobError(f"Failed to delete Job {job_name}: {exc}") from exc

    @staticmethod
    def _serialized(value: Any) -> Any:
        return client.ApiClient().sanitize_for_serialization(value)

    _SPEC_HASH_ANNOTATION = "kube-worker.local/spec-sha256"
    _API_DEFAULTS: dict[tuple[str, ...], Any] = {
        ("completionMode",): "NonIndexed",
        ("completions",): 1,
        ("manualSelector",): False,
        ("parallelism",): 1,
        ("suspend",): False,
        ("template", "spec", "containers", "*", "imagePullPolicy"): "IfNotPresent",
        ("template", "spec", "containers", "*", "resources"): {},
        ("template", "spec", "containers", "*", "terminationMessagePath"): "/dev/termination-log",
        ("template", "spec", "containers", "*", "terminationMessagePolicy"): "File",
        ("template", "spec", "initContainers", "*", "imagePullPolicy"): "IfNotPresent",
        ("template", "spec", "initContainers", "*", "resources"): {},
        ("template", "spec", "initContainers", "*", "terminationMessagePath"): "/dev/termination-log",
        ("template", "spec", "initContainers", "*", "terminationMessagePolicy"): "File",
        ("template", "spec", "dnsPolicy"): "ClusterFirst",
        ("template", "spec", "enableServiceLinks"): True,
        ("template", "spec", "preemptionPolicy"): "PreemptLowerPriority",
        ("template", "spec", "schedulerName"): "default-scheduler",
        ("template", "spec", "securityContext"): {},
        ("template", "spec", "serviceAccount"): "default",
        ("template", "spec", "serviceAccountName"): "default",
        ("template", "spec", "terminationGracePeriodSeconds"): 30,
    }

    @classmethod
    def _normalized_job_spec(cls, spec: client.V1JobSpec, intended: Any | None = None) -> Any:
        serialized = cls._serialized(spec)
        intended_serialized = cls._serialized(intended) if intended is not None else serialized
        return cls._normalize_spec_value(serialized, intended_serialized, ())

    @classmethod
    def _normalize_spec_value(cls, value: Any, intended: Any, path: tuple[str, ...]) -> Any:
        if isinstance(value, Mapping):
            intended_mapping = intended if isinstance(intended, Mapping) else {}
            if path == ("template", "metadata", "labels"):
                return {key: value.get(key) for key in intended_mapping}
            normalized: dict[str, Any] = {}
            for key, item in value.items():
                item_path = (*path, key)
                if key not in intended_mapping and cls._is_api_populated(item_path, item):
                    continue
                normalized[key] = cls._normalize_spec_value(item, intended_mapping.get(key), item_path)
            return normalized
        if isinstance(value, list):
            intended_items = intended if isinstance(intended, list) else []
            return [
                cls._normalize_spec_value(item, intended_items[index] if index < len(intended_items) else None, (*path, "*"))
                for index, item in enumerate(value)
            ]
        return value

    @classmethod
    def _is_api_populated(cls, path: tuple[str, ...], value: Any) -> bool:
        if path == ("selector",):
            return True
        return path in cls._API_DEFAULTS and value == cls._API_DEFAULTS[path]

    @classmethod
    def _spec_hash(cls, spec: client.V1JobSpec) -> str:
        serialized = json.dumps(cls._serialized(spec), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(serialized.encode()).hexdigest()

    @classmethod
    def _stamp_spec_hash(cls, job: client.V1Job) -> str:
        digest = cls._spec_hash(job.spec)
        annotations = dict(job.metadata.annotations or {})
        supplied_digest = annotations.get(cls._SPEC_HASH_ANNOTATION)
        if supplied_digest is not None and supplied_digest != digest:
            raise KubeJobError(f"Job {job.metadata.name} has an invalid intended spec annotation")
        annotations[cls._SPEC_HASH_ANNOTATION] = digest
        job.metadata.annotations = annotations
        return digest

    @classmethod
    def _validate_existing_job(cls, intended: client.V1Job, existing: client.V1Job, intended_spec_hash: str) -> None:
        intended_labels = intended.metadata.labels or {}
        existing_metadata = getattr(existing, "metadata", None)
        existing_labels = existing_metadata.labels if existing_metadata else None
        existing_annotations = existing_metadata.annotations if existing_metadata else None
        existing_spec = getattr(existing, "spec", None)
        if (
            existing_metadata is None
            or existing_metadata.name != intended.metadata.name
            or existing_metadata.namespace != intended.metadata.namespace
            or existing_metadata.deletion_timestamp is not None
            or any((existing_labels or {}).get(key) != value for key, value in intended_labels.items())
            or (existing_annotations or {}).get(cls._SPEC_HASH_ANNOTATION) != intended_spec_hash
            or existing_spec is None
            or cls._normalized_job_spec(existing_spec, intended.spec) != cls._normalized_job_spec(intended.spec)
        ):
            raise KubeJobError(f"Existing Job {intended.metadata.name} does not match intended spec and ownership")

    @classmethod
    def validate_existing_job(cls, intended: client.V1Job, existing: client.V1Job) -> None:
        """Fail closed unless an observed Job is the exact deterministic replay."""
        cls._validate_existing_job(intended, existing, cls._stamp_spec_hash(intended))

    def create(self, job: client.V1Job, *, delete_existing: bool = False) -> str:
        name = job.metadata.name
        namespace = job.metadata.namespace
        if not name or not namespace:
            raise KubeJobError("Job metadata.name and metadata.namespace are required")

        intended_spec_hash = self._stamp_spec_hash(job)

        if delete_existing:
            self.delete(name, namespace)

        api = batch_api()
        try:
            api.create_namespaced_job(namespace=namespace, body=job)
        except ApiException as exc:
            if exc.status != 409:
                raise KubeJobError(f"Failed to create Job {name}: {exc}") from exc
            try:
                existing = api.read_namespaced_job(name=name, namespace=namespace)
            except ApiException as read_exc:
                raise KubeJobError(f"Failed to validate existing Job {name}: {read_exc}") from read_exc
            if existing is None:
                raise KubeJobError(f"Failed to validate existing Job {name}: Job was not found")
            self._validate_existing_job(job, existing, intended_spec_hash)
            logger.info("Job %s already exists with matching spec and ownership in namespace %s", name, namespace)
        return name

    @staticmethod
    def _secret_data(secret: client.V1Secret) -> dict[str, bytes]:
        data: dict[str, bytes] = {}
        for key, value in (secret.data or {}).items():
            try:
                data[key] = base64.b64decode(value, validate=True)
            except (ValueError, TypeError) as exc:
                raise KubeJobError(f"Secret {secret.metadata.name} contains invalid base64 data") from exc
        for key, value in (secret.string_data or {}).items():
            data[key] = value.encode()
        return data

    @classmethod
    def _validate_existing_secret(cls, intended: client.V1Secret, existing: client.V1Secret) -> None:
        intended_labels = intended.metadata.labels or {}
        existing_labels = existing.metadata.labels or {}
        if cls._secret_data(existing) != cls._secret_data(intended) or any(
            existing_labels.get(key) != value for key, value in intended_labels.items()
        ):
            raise KubeJobError(f"Existing Secret {intended.metadata.name} does not match intended data and ownership")

    def create_secret(self, secret: client.V1Secret) -> str:
        """Create a Secret, validating data and ownership on deterministic replay."""
        name = secret.metadata.name
        namespace = secret.metadata.namespace
        if not name or not namespace:
            raise KubeJobError("Secret metadata.name and metadata.namespace are required")
        api = core_api()
        try:
            api.create_namespaced_secret(namespace=namespace, body=secret)
        except ApiException as exc:
            if exc.status != 409:
                raise KubeJobError(f"Failed to create Secret {name}: {exc}") from exc
            try:
                existing = api.read_namespaced_secret(name=name, namespace=namespace)
            except ApiException as read_exc:
                raise KubeJobError(f"Failed to validate existing Secret {name}: {read_exc}") from read_exc
            self._validate_existing_secret(secret, existing)
            logger.info("Secret %s already exists with matching data and ownership in namespace %s", name, namespace)
        return name

    def delete_secret(self, secret_name: str, namespace: str) -> None:
        try:
            core_api().delete_namespaced_secret(
                name=secret_name,
                namespace=namespace,
                body=client.V1DeleteOptions(propagation_policy="Background"),
            )
        except ApiException as exc:
            if exc.status != 404:
                raise KubeJobError(f"Failed to delete Secret {secret_name}: {exc}") from exc
