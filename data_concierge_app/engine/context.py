"""RunContext: execution-scoped configuration passed to every node."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class RunContext:
    run_id: str
    pipeline_id: str
    pipeline_name: str
    params: dict[str, Any] = field(default_factory=dict)
    node_env: str | None = None

    _TEMPLATE_RE = re.compile(r"\{\{\s*ctx\.(\w+)\s*\}\}")

    def resolve_template(self, value: Any) -> Any:
        """Recursively resolve {{ ctx.param }} templates in a value."""
        if isinstance(value, str):

            def _replacer(match: re.Match) -> str:
                key = match.group(1)
                if key not in self.params:
                    return ""
                resolved = self.params[key]
                if resolved is None:
                    return ""
                return str(resolved)

            return self._TEMPLATE_RE.sub(_replacer, value)
        if isinstance(value, dict):
            return {k: self.resolve_template(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.resolve_template(v) for v in value]
        return value

    def resolve_params(self, params: dict[str, Any]) -> dict[str, Any]:
        """Resolve all templates in a node's params dict."""
        return self.resolve_template(params)

    def report_progress(
        self,
        message: str = "",
        *,
        processed: int | None = None,
        total: int | None = None,
        node_id: str | None = None,
        phase: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        """Publish fine-grained live progress for this run (no-op without Redis).

        Optional and throttled: nodes may call this from long loops so the UI can
        show counters while running. Run status remains driven by Postgres.

        ``node_id`` defaults to the currently executing node (set by the executor's
        ``node_log_scope``) so progress is keyed per node and parallel nodes in a
        group do not overwrite each other.
        """
        from data_concierge_app._vendor.kube_worker import ProgressSnapshot
        from data_concierge_app.engine.worker_state import get_worker_store, progress_work_id
        from data_concierge_app.run_logging.context import node_id_var

        store = get_worker_store()
        if not store.enabled:
            return

        resolved_node_id = node_id if node_id is not None else node_id_var.get()
        if not resolved_node_id:
            return

        payload: dict[str, Any] = dict(extra or {})
        payload["node_id"] = resolved_node_id
        if phase is not None:
            payload["phase"] = phase

        store.report(
            ProgressSnapshot(
                work_id=progress_work_id(self.run_id, resolved_node_id),
                status="running",
                message=message,
                processed=processed,
                total=total,
                extra=payload or None,
            )
        )
