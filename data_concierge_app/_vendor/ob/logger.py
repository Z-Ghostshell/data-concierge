"""Shared logging setup: a thin, opinionated wrapper over stdlib ``logging``.

This module used to ship logs to GCP Cloud Logging and carried a Gunicorn
pre-init buffer, an unreachable file-handler feature, and an ``atexit`` flush.
None of that was ever switched on (``ENABLE_CLOUD_LOG`` was set nowhere), so it
was removed along with the OpenTelemetry/``google-cloud-*`` dependency tree that
all 13 consumers inherited. See ``docs/ob-teardown-plan.md``.

What remains is deliberately small:

- :func:`get_logger` returns a stdlib logger and, on first call, configures the
  root logger. **That configuration is not optional.** Most consumers never call
  :func:`initialize_for_worker`, so without it their records would fall through
  to Python's ``lastResort`` handler, which emits WARNING and above only — INFO
  logs would silently disappear.
- :func:`initialize_for_worker` lets an application configure explicitly (and
  pick the level) before any logger is requested.
"""

from __future__ import annotations

import logging
import os
import sys
import threading

DEFAULT_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
FORMAT_WITHOUT_TIMESTAMP = "%(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Third-party loggers are chatty at INFO; keep them at WARNING as before.
_NOISY_LOGGERS = (
    "requests",
    "urllib3",
    "google",
    "google.genai",
    "httpx",
    "httpcore",
)

_lock = threading.Lock()
_is_configured = False


def _configure(level: int, format_string: str | None, include_timestamp: bool) -> None:
    """Install a single stdout handler on the root logger. Runs once per process."""
    global _is_configured
    with _lock:
        if _is_configured:
            return

        if format_string is None:
            format_string = DEFAULT_FORMAT if include_timestamp else FORMAT_WITHOUT_TIMESTAMP

        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(level)
        handler.setFormatter(logging.Formatter(format_string, datefmt=DATE_FORMAT))

        root_logger = logging.getLogger()
        # Replace rather than append, so repeated configuration cannot duplicate
        # output, and so a handler installed by an imported library loses.
        root_logger.handlers.clear()
        root_logger.addHandler(handler)
        root_logger.setLevel(level)

        for name in _NOISY_LOGGERS:
            logging.getLogger(name).setLevel(logging.WARNING)

        _is_configured = True


def initialize_for_worker(
    level: int = logging.INFO,
    format_string: str | None = None,
    log_name: str | None = None,
    include_timestamp: bool = True,
) -> None:
    """Configure logging explicitly, before any :func:`get_logger` call.

    ``log_name`` is accepted and ignored: it named the GCP Cloud Logging log
    stream, and cloud shipping has been removed. The parameter is retained so
    existing callers keep working.
    """
    del log_name  # only meaningful for Cloud Logging, which no longer exists here
    _configure(level=level, format_string=format_string, include_timestamp=include_timestamp)


def get_logger(name: str) -> logging.Logger:
    """Return a logger, configuring the root logger on first use.

    The configure-on-first-use behaviour is what most consumers rely on; see the
    module docstring before removing it.
    """
    if not _is_configured:
        _configure(level=_default_level(), format_string=None, include_timestamp=True)
    return logging.getLogger(name)


def _default_level() -> int:
    """Resolve the default level from ``LOG_LEVEL``, falling back to INFO."""
    raw = os.getenv("LOG_LEVEL", "").strip().upper()
    if not raw:
        return logging.INFO
    level = logging.getLevelName(raw)
    if isinstance(level, int):
        return level
    logging.getLogger(__name__).warning("Ignoring unknown LOG_LEVEL=%r; using INFO", raw)
    return logging.INFO


class HealthCheckFilter(logging.Filter):
    """Drop uvicorn access-log records for health-check endpoints.

    Not installed by default. Apply it in the application that wants it::

        logging.getLogger("uvicorn.access").addFilter(HealthCheckFilter())
    """

    DEFAULT_ENDPOINTS = ("GET /", "GET /v1/health", "GET /health", "HEAD /", "HEAD /v1/health", "HEAD /health")

    def __init__(self, endpoints_to_filter: tuple[str, ...] | list[str] | None = None) -> None:
        super().__init__()
        self.endpoints_to_filter = tuple(endpoints_to_filter or self.DEFAULT_ENDPOINTS)

    def filter(self, record: logging.LogRecord) -> bool:
        # uvicorn's access formatter passes (client, method, path, http_version,
        # status). Anything else is not an access record and passes through.
        args = record.args
        if not isinstance(args, tuple) or len(args) < 5:
            return True
        try:
            request_line = f"{args[1]} {args[2]}"
        except (IndexError, TypeError):
            return True
        return request_line not in self.endpoints_to_filter
