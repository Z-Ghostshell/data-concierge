from __future__ import annotations

import os
from typing import Any

from kubernetes import client

DEFAULT_SKIP_ENV_PREFIXES: tuple[str, ...] = ("KUBERNETES_",)
DEFAULT_SKIP_ENV_KEY_PREFIXES: tuple[str, ...] = ("WORKER_KUBE_",)
DEFAULT_SKIP_ENV_KEYS: frozenset[str] = frozenset(
    {
        "HOSTNAME",
        "WORKER_MODE",
        # Each worker Job pod needs its own identity (falls back to pod HOSTNAME).
        "WORKER_ID",
        "SERVER_GRACEFUL_SHUTDOWN_SECONDS",
    }
)


def clone_container_env(
    *,
    skip_prefixes: tuple[str, ...] = DEFAULT_SKIP_ENV_PREFIXES,
    skip_key_prefixes: tuple[str, ...] = DEFAULT_SKIP_ENV_KEY_PREFIXES,
    skip_keys: frozenset[str] = DEFAULT_SKIP_ENV_KEYS,
    extra_env: dict[str, str] | None = None,
    fallback_env: dict[str, str] | None = None,
    worker_mode_value: str = "in_node",
) -> list[client.V1EnvVar]:
    """Copy the scheduler pod environment into a worker Job, with safe exclusions."""
    env: list[client.V1EnvVar] = []
    seen: set[str] = set()

    def _should_skip(key: str) -> bool:
        if key in skip_keys:
            return True
        if any(key.startswith(prefix) for prefix in skip_prefixes):
            return True
        if any(key.startswith(prefix) for prefix in skip_key_prefixes):
            return True
        return False

    for key, value in os.environ.items():
        if key in seen or _should_skip(key):
            continue
        env.append(client.V1EnvVar(name=key, value=value))
        seen.add(key)

    if fallback_env:
        for key, value in fallback_env.items():
            if key in seen or _should_skip(key) or value in (None, ""):
                continue
            env.append(client.V1EnvVar(name=key, value=str(value)))
            seen.add(key)

    if extra_env:
        for key, value in extra_env.items():
            if value is None:
                continue
            env.append(client.V1EnvVar(name=key, value=str(value)))
            seen.add(key)

    env.append(client.V1EnvVar(name="WORKER_MODE", value=worker_mode_value))
    return env


def settings_fields_to_env(settings: Any, *, skip_keys: frozenset[str] = DEFAULT_SKIP_ENV_KEYS) -> dict[str, str]:
    """Serialize pydantic/dataclass settings fields for worker env fallback."""
    fields = getattr(settings.__class__, "model_fields", None) or getattr(settings.__class__, "__dataclass_fields__", {})
    result: dict[str, str] = {}
    for field_name in fields:
        if field_name.startswith("WORKER_KUBE_") or field_name in skip_keys:
            continue
        value = getattr(settings, field_name)
        if value is None or value == "":
            continue
        if isinstance(value, str | int | float | bool):
            result[field_name] = str(value)
    return result
