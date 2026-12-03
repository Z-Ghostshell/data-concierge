import { Activity, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, Run } from "../api/client";
import RunHistoryList from "../components/RunHistoryList";
import { partitionActiveRuns } from "../lib/runHistory";

const POLL_MS = 2000;

export default function RunList() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cancellingRunId, setCancellingRunId] = useState<string | null>(null);

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setRefreshing(true);
    try {
      const data = await api.runs.listAll();
      setRuns(data);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    const interval = setInterval(() => load(true), POLL_MS);
    return () => clearInterval(interval);
  }, [load]);

  const { active, rest } = partitionActiveRuns(runs);
  const hasActive = active.length > 0;

  const cancelRun = async (runId: string) => {
    setCancellingRunId(runId);
    try {
      await api.runs.cancel(runId);
      await load(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setCancellingRunId(null);
    }
  };

  if (loading) {
    return (
      <div className="text-slate-500 py-12 text-center">Loading runs...</div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold text-slate-900 flex items-center gap-2">
          <Activity className="w-6 h-6 text-concierge-600" />
          Runs
        </h1>
        <div className="flex items-center gap-3">
          {hasActive && (
            <span className="text-xs text-blue-700 bg-blue-50 border border-blue-200 px-2 py-1 rounded-full">
              {active.length} active · refreshes every {POLL_MS / 1000}s
            </span>
          )}
          <button
            type="button"
            onClick={() => load()}
            disabled={refreshing}
            className="flex items-center gap-1 text-sm text-slate-600 hover:text-concierge-600 disabled:opacity-50"
          >
            <RefreshCw
              className={`w-4 h-4 ${refreshing ? "animate-spin" : ""}`}
            />
            Refresh
          </button>
          <span className="text-sm text-slate-500">
            {runs.length} run{runs.length !== 1 ? "s" : ""}
          </span>
        </div>
      </div>

      {error && (
        <div className="mb-4 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          {error}
        </div>
      )}

      {hasActive && (
        <div className="bg-white rounded-lg border border-blue-200 mb-6 overflow-hidden">
          <div className="px-4 py-3 border-b border-blue-100 bg-blue-50/80">
            <h2 className="text-sm font-medium text-blue-900">
              Active ({active.length})
            </h2>
          </div>
          <RunHistoryList
            runs={active}
            showPipeline
            emptyMessage="No active runs"
            onCancel={(runId) => void cancelRun(runId)}
            cancellingRunId={cancellingRunId}
          />
        </div>
      )}

      <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-100">
          <h2 className="text-sm font-medium text-slate-700">
            {hasActive ? "Recent" : "All runs"}
          </h2>
        </div>
        <RunHistoryList
          runs={rest}
          showPipeline
          emptyMessage={
            runs.length === 0
              ? "No runs yet. Trigger a pipeline from its detail page."
              : "No completed runs"
          }
        />
      </div>
    </div>
  );
}
