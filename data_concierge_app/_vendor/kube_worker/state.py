"""Shared worker-state side channel for kube worker mode.

Redis is used as a cross-pod-coherent side channel for *ephemeral* worker
signals that the durable store (gcsfuse JSON / Postgres) cannot surface in
real time when the worker Job pod and the API pod do not share a filesystem.

Two channels live in the same store:

- **progress**: worker writes a :class:`ProgressSnapshot`, scheduler reads it.
- **cancel**: scheduler sets a cancel flag, worker polls it.

Durable terminal state stays where it is. Redis is display + control only and
must never drive Job lifecycle / reconcile decisions.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol, runtime_checkable

logger = logging.getLogger(__name__)

TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})

_DEFAULT_TTL_SECONDS = 86_400
_DEFAULT_THROTTLE_SECONDS = 1.0


@dataclass
class ProgressSnapshot:
    """A point-in-time view of a unit of work, keyed by ``work_id``.

    Counters are optional: batch tasks map cleanly to ``processed``/``total``,
    while DAG runs put structured detail in ``extra`` (e.g. ``phase``,
    ``node_id``, ``nodes_done``, ``nodes_total``, app ``usage``).
    """

    work_id: str
    status: str | None = None
    message: str = ""
    processed: int | None = None
    total: int | None = None
    updated_at: float = field(default_factory=time.time)
    extra: dict[str, Any] | None = None

    def is_terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, raw: str | bytes | None) -> ProgressSnapshot | None:
        if not raw:
            return None
        try:
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8")
            data = json.loads(raw)
            return cls(**{key: data.get(key) for key in cls.__dataclass_fields__})
        except Exception:
            logger.debug("Failed to parse ProgressSnapshot from %r", raw, exc_info=True)
            return None


@runtime_checkable
class ProgressReporter(Protocol):
    """Worker-state interface implemented by Redis and no-op stores."""

    def report(self, snapshot: ProgressSnapshot) -> None: ...

    def get(self, work_id: str) -> ProgressSnapshot | None: ...

    def request_cancel(self, work_id: str) -> None: ...

    def is_cancel_requested(self, work_id: str) -> bool: ...

    def clear(self, work_id: str) -> None: ...

    @property
    def enabled(self) -> bool: ...


class NullWorkerStore:
    """No-op store used when no Redis URL is configured (in_node / local)."""

    @property
    def enabled(self) -> bool:
        return False

    def report(self, snapshot: ProgressSnapshot) -> None:
        return None

    def get(self, work_id: str) -> ProgressSnapshot | None:
        return None

    def request_cancel(self, work_id: str) -> None:
        return None

    def is_cancel_requested(self, work_id: str) -> bool:
        return False

    def clear(self, work_id: str) -> None:
        return None


class RedisWorkerStore:
    """Redis-backed worker-state store.

    Never raises into task execution: connection / command failures are logged
    and swallowed so progress reporting can never fail a real task.
    """

    def __init__(
        self,
        *,
        url: str,
        prefix: str = "worker",
        ttl_seconds: int = _DEFAULT_TTL_SECONDS,
        throttle_seconds: float = _DEFAULT_THROTTLE_SECONDS,
        client: Any | None = None,
    ) -> None:
        self._url = url
        self._prefix = prefix.rstrip(":")
        self._ttl_seconds = ttl_seconds
        self._throttle_seconds = throttle_seconds
        self._client = client
        self._client_failed = False
        self._lock = threading.Lock()
        self._last_write_at: dict[str, float] = {}
        self._last_status: dict[str, str | None] = {}

    @property
    def enabled(self) -> bool:
        return True

    def _progress_key(self, work_id: str) -> str:
        return f"{self._prefix}:progress:{work_id}"

    def _cancel_key(self, work_id: str) -> str:
        return f"{self._prefix}:cancel:{work_id}"

    def _get_client(self) -> Any | None:
        if self._client is not None:
            return self._client
        if self._client_failed:
            return None
        try:
            import redis  # imported lazily so the dep is optional at import time

            self._client = redis.from_url(self._url)
        except Exception:
            logger.warning("Failed to connect worker-state Redis at %s; disabling", self._url, exc_info=True)
            self._client_failed = True
            return None
        return self._client

    def _should_write(self, snapshot: ProgressSnapshot) -> bool:
        # Always flush terminal states and status transitions; otherwise throttle.
        if snapshot.is_terminal():
            return True
        with self._lock:
            last_status = self._last_status.get(snapshot.work_id)
            if last_status != snapshot.status:
                return True
            last_at = self._last_write_at.get(snapshot.work_id, 0.0)
            return (time.monotonic() - last_at) >= self._throttle_seconds

    def _mark_written(self, snapshot: ProgressSnapshot) -> None:
        with self._lock:
            self._last_write_at[snapshot.work_id] = time.monotonic()
            self._last_status[snapshot.work_id] = snapshot.status

    def report(self, snapshot: ProgressSnapshot) -> None:
        if not self._should_write(snapshot):
            return
        client = self._get_client()
        if client is None:
            return
        try:
            client.set(self._progress_key(snapshot.work_id), snapshot.to_json(), ex=self._ttl_seconds)
            self._mark_written(snapshot)
        except Exception:
            logger.warning("Failed to report progress for %s", snapshot.work_id, exc_info=True)

    def get(self, work_id: str) -> ProgressSnapshot | None:
        client = self._get_client()
        if client is None:
            return None
        try:
            return ProgressSnapshot.from_json(client.get(self._progress_key(work_id)))
        except Exception:
            logger.warning("Failed to read progress for %s", work_id, exc_info=True)
            return None

    def request_cancel(self, work_id: str) -> None:
        client = self._get_client()
        if client is None:
            return
        try:
            client.set(self._cancel_key(work_id), "1", ex=self._ttl_seconds)
        except Exception:
            logger.warning("Failed to request cancel for %s", work_id, exc_info=True)

    def is_cancel_requested(self, work_id: str) -> bool:
        client = self._get_client()
        if client is None:
            return False
        try:
            return bool(client.exists(self._cancel_key(work_id)))
        except Exception:
            logger.warning("Failed to read cancel flag for %s", work_id, exc_info=True)
            return False

    def clear(self, work_id: str) -> None:
        client = self._get_client()
        if client is not None:
            try:
                client.delete(self._progress_key(work_id), self._cancel_key(work_id))
            except Exception:
                logger.warning("Failed to clear worker state for %s", work_id, exc_info=True)
        with self._lock:
            self._last_write_at.pop(work_id, None)
            self._last_status.pop(work_id, None)


def create_worker_store(
    url: str | None = None,
    prefix: str | None = None,
    *,
    ttl_seconds: int = _DEFAULT_TTL_SECONDS,
    throttle_seconds: float = _DEFAULT_THROTTLE_SECONDS,
) -> ProgressReporter:
    """Build a worker-state store from explicit args or ``WORKER_STATE_*`` env.

    Returns a :class:`NullWorkerStore` when no Redis URL is configured, so the
    caller can use the same code path with or without Redis.
    """
    resolved_url = url if url is not None else os.getenv("WORKER_STATE_REDIS_URL", "")
    if not resolved_url:
        return NullWorkerStore()
    resolved_prefix = prefix if prefix is not None else os.getenv("WORKER_STATE_REDIS_PREFIX", "worker")
    return RedisWorkerStore(
        url=resolved_url,
        prefix=resolved_prefix,
        ttl_seconds=ttl_seconds,
        throttle_seconds=throttle_seconds,
    )
