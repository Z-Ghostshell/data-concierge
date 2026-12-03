"""Record-level progress for batch nodes.

A single helper that handles both surfaces a long-running node loop needs:

- **Run logs** (Postgres): a human-readable bar every ``log_every`` items and on
  the final item, matching the cadence documented in ``docs/node-design.md``.
- **Live UI** (Redis side channel): a throttled per-node ``ProgressSnapshot`` so
  the dashboard can show ``5/18 properties`` while the node runs.

``run_id`` and ``node_id`` are read from the run-logging context vars set by the
executor (``run_log_scope`` / ``node_log_scope``), so integrations deep in a call
stack do not need ``RunContext`` threaded through them. Both surfaces degrade
gracefully: no run scope means logs only; no Redis means UI is skipped.
"""

from __future__ import annotations

import logging

from data_concierge_app.run_logging.context import node_id_var, run_id_var

_BAR_WIDTH = 30


def format_progress_bar(completed: int, total: int, *, width: int = _BAR_WIDTH) -> str:
    if total <= 0:
        return f"[{'?' * width}] {completed}/?"
    ratio = min(1.0, completed / total)
    filled = int(width * ratio)
    bar = "█" * filled + "░" * (width - filled)
    pct = int(100 * ratio)
    return f"[{bar}] {completed}/{total} ({pct}%)"


logger = logging.getLogger(__name__)

DEFAULT_LOG_EVERY = 25


class RecordProgress:
    """Track processed/total over a batch of records, for logs + live UI."""

    def __init__(
        self,
        *,
        total: int,
        label: str,
        log_every: int = DEFAULT_LOG_EVERY,
        unit: str = "records",
    ) -> None:
        self.total = max(0, total)
        self.label = label
        self.log_every = max(1, log_every)
        self.unit = unit
        self.processed = 0

    def tick(self, message: str = "") -> None:
        """Advance by one processed record."""
        self.processed += 1
        self._emit(message)

    def set(self, processed: int, *, message: str = "") -> None:
        """Set the processed count directly (for resumed or skipping loops)."""
        self.processed = max(0, processed)
        self._emit(message)

    def finish(self, summary: str = "") -> None:
        """Emit a final bar and clear the live key (durable logs remain)."""
        if self.processed and self.processed % self.log_every != 0:
            logger.info("%s %s", self.label, format_progress_bar(self.processed, self.total))
        if summary:
            logger.info("%s complete: %s", self.label, summary)
        run_id = run_id_var.get()
        node_id = node_id_var.get()
        if run_id and node_id:
            from data_concierge_app.engine.worker_state import clear_node_progress

            clear_node_progress(run_id, node_id)

    def _emit(self, message: str) -> None:
        on_interval = self.processed % self.log_every == 0
        on_last = self.total and self.processed >= self.total
        if on_interval or on_last:
            logger.info("%s %s", self.label, format_progress_bar(self.processed, self.total))
        self._report(message)

    def _report(self, message: str) -> None:
        run_id = run_id_var.get()
        node_id = node_id_var.get()
        if not run_id or not node_id:
            return
        from data_concierge_app._vendor.kube_worker import ProgressSnapshot
        from data_concierge_app.engine.worker_state import get_worker_store, progress_work_id

        store = get_worker_store()
        if not store.enabled:
            return
        store.report(
            ProgressSnapshot(
                work_id=progress_work_id(run_id, node_id),
                status="running",
                message=message or f"{self.processed}/{self.total} {self.unit}",
                processed=self.processed,
                total=self.total,
                extra={"node_id": node_id, "unit": self.unit, "label": self.label},
            )
        )
