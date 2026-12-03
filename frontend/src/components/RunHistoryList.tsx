import { Link } from "react-router-dom";
import { XCircle } from "lucide-react";
import type { Run } from "../api/client";
import NodeStatusBadge from "./NodeStatusBadge";
import { ACTIVE_RUN_STATUSES } from "../lib/runHistory";

function runDuration(run: Run): string | null {
  if (!run.started_at) return null;
  const end = run.finished_at ? new Date(run.finished_at) : new Date();
  const sec = Math.round(
    (end.getTime() - new Date(run.started_at).getTime()) / 1000,
  );
  if (sec < 60) return `${sec}s`;
  const min = Math.floor(sec / 60);
  return `${min}m ${sec % 60}s`;
}

type Props = {
  runs: Run[];
  showPipeline?: boolean;
  emptyMessage?: string;
  onCancel?: (runId: string) => void;
  cancellingRunId?: string | null;
};

export default function RunHistoryList({
  runs,
  showPipeline = false,
  emptyMessage = "No runs yet",
  onCancel,
  cancellingRunId = null,
}: Props) {
  if (runs.length === 0) {
    return (
      <div className="p-8 text-center text-sm text-slate-500">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="divide-y divide-slate-100">
      {runs.map((r) => (
        <div
          key={r.id}
          className="flex items-center justify-between gap-4 px-4 py-3 hover:bg-slate-50"
        >
          <div className="flex items-center gap-3 min-w-0">
            <NodeStatusBadge status={r.status} />
            <Link
              to={`/runs/${r.id}`}
              className="text-sm font-mono text-concierge-700 hover:underline shrink-0"
            >
              {r.id.slice(0, 8)}
            </Link>
            {showPipeline && (
              <Link
                to={`/pipelines/${r.pipeline_id}`}
                className="text-sm text-slate-600 hover:text-concierge-600 truncate"
                title={r.pipeline_name ?? r.pipeline_id}
              >
                {r.pipeline_name ?? "pipeline"}
              </Link>
            )}
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-500 shrink-0">
            {runDuration(r) && <span>{runDuration(r)}</span>}
            {r.started_at && (
              <span className="hidden sm:inline">
                {new Date(r.started_at).toLocaleString()}
              </span>
            )}
            {r.target_node_id && (
              <span className="bg-slate-100 px-1.5 py-0.5 rounded font-mono">
                from: {r.target_node_id}
              </span>
            )}
            {onCancel && ACTIVE_RUN_STATUSES.has(r.status) && (
              <button
                type="button"
                onClick={() => onCancel(r.id)}
                disabled={cancellingRunId === r.id}
                className="text-xs border border-amber-200 text-amber-700 px-2 py-1 rounded flex items-center gap-1 hover:bg-amber-50 disabled:opacity-50"
              >
                <XCircle className="w-3.5 h-3.5" />
                {cancellingRunId === r.id ? "Cancelling…" : "Cancel"}
              </button>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
