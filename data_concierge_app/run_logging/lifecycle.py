"""Structured lifecycle log lines for pipeline runs."""

from __future__ import annotations

import logging

_logger = logging.getLogger("data_concierge_app.run_logging.lifecycle")


def log_run_started(pipeline_name: str) -> None:
    _logger.info("Run started for pipeline %s", pipeline_name)


def log_run_finished(status: str) -> None:
    _logger.info("Run finished with status %s", status)


def log_node_started(node_id: str, node_type: str) -> None:
    _logger.info("Node %s (%s) started", node_id, node_type)


def log_node_finished(node_id: str, duration_ms: int, status: str) -> None:
    _logger.info("Node %s finished with status %s in %dms", node_id, status, duration_ms)


def log_node_retry(node_id: str, attempt: int, max_attempts: int, error: str, delay_seconds: float) -> None:
    _logger.warning(
        "Node %s attempt %d/%d failed: %s. Retrying in %.1fs...",
        node_id,
        attempt,
        max_attempts,
        error,
        delay_seconds,
    )
