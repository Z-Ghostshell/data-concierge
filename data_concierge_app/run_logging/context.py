"""Execution-scoped context for run log attribution."""

from __future__ import annotations

from contextvars import ContextVar

run_id_var: ContextVar[str | None] = ContextVar("run_log_run_id", default=None)
node_id_var: ContextVar[str | None] = ContextVar("run_log_node_id", default=None)
