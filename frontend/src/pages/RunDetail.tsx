import { ArrowLeft, Clock, RotateCcw, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, RunDetail as RunDetailType } from "../api/client";
import MixedShapeErrorPanel from "../components/MixedShapeErrorPanel";
import NodeStatusBadge from "../components/NodeStatusBadge";
import RunArtifactsPanel from "../components/RunArtifactsPanel";
import RunEnvironmentPanel from "../components/RunEnvironmentPanel";
import RunLogsPanel from "../components/RunLogsPanel";
import RunProgressBar from "../components/RunProgressBar";
import { parseMixedShapeFromErrorMessage } from "../lib/mixedShapeError";

type Tab = "overview" | "env" | "artifacts" | "logs";

const ACTIVE_RUN_STATUSES = new Set(["pending", "running"]);
const CANCELLABLE_STEP_STATUSES = new Set(["pending", "running"]);
const RESTARTABLE_STEP_STATUSES = new Set(["cancelled", "failed", "skipped"]);

export default function RunDetail() {
  const { id } = useParams<{ id: string }>();
  const [run, setRun] = useState<RunDetailType | null>(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<Tab>("overview");
  const [cancellingNodeId, setCancellingNodeId] = useState<string | null>(null);
  const [cancellingRun, setCancellingRun] = useState(false);
  const [restartingNodeId, setRestartingNodeId] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!id) return;
    setRun(await api.runs.get(id));
    setLoading(false);
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const status = run?.status;
    if (
      !id ||
      status == null ||
      status === "success" ||
      status === "failed" ||
      status === "cancelled"
    )
      return;
    const interval = setInterval(async () => {
      const updated = await api.runs.get(id);
      setRun(updated);
      if (
        updated.status === "success" ||
        updated.status === "failed" ||
        updated.status === "cancelled"
      ) {
        clearInterval(interval);
      }
    }, 2000);
    return () => clearInterval(interval);
  }, [id, run?.status]);

  const cancelStep = async (nodeId: string) => {
    if (!id) return;
    setCancellingNodeId(nodeId);
    try {
      setRun(await api.runs.cancelStep(id, nodeId));
    } finally {
      setCancellingNodeId(null);
    }
  };

  const cancelRun = async () => {
    if (!id) return;
    setCancellingRun(true);
    try {
      setRun(await api.runs.cancel(id));
    } finally {
      setCancellingRun(false);
    }
  };

  const restartStep = async (nodeId: string) => {
    if (!id) return;
    setRestartingNodeId(nodeId);
    try {
      setRun(await api.runs.restartStep(id, nodeId));
    } finally {
      setRestartingNodeId(null);
    }
  };

  if (loading || !run || !id) {
    return <div className="text-slate-500 py-12 text-center">Loading...</div>;
  }

  const duration =
    run.started_at && run.finished_at
      ? Math.round(
          (new Date(run.finished_at).getTime() -
            new Date(run.started_at).getTime()) /
            1000,
        )
      : null;

  return (
    <div>
      <Link
        to={`/pipelines/${run.pipeline_id}`}
        className="text-sm text-slate-500 hover:text-concierge-600 flex items-center gap-1 mb-4"
      >
        <ArrowLeft className="w-4 h-4" /> Back to{" "}
        {run.pipeline_name || "pipeline"}
      </Link>

      <div className="flex items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-3">
          <NodeStatusBadge status={run.status} size="lg" />
          <div>
            <h1 className="text-xl font-semibold text-slate-900">
              Run {run.id.slice(0, 8)}
            </h1>
            <div className="flex items-center gap-3 text-sm text-slate-500 mt-0.5">
              {run.pipeline_name && <span>{run.pipeline_name}</span>}
              {run.started_at && (
                <span className="flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" />
                  {new Date(run.started_at).toLocaleString()}
                </span>
              )}
              {duration !== null && <span>{duration}s</span>}
            </div>
          </div>
        </div>
        {ACTIVE_RUN_STATUSES.has(run.status) && (
          <button
            type="button"
            onClick={() => void cancelRun()}
            disabled={cancellingRun}
            className="text-sm border border-amber-200 text-amber-700 px-3 py-1.5 rounded flex items-center gap-1.5 hover:bg-amber-50 disabled:opacity-50 shrink-0"
          >
            <XCircle className="w-4 h-4" />
            {cancellingRun ? "Cancelling…" : "Cancel run"}
          </button>
        )}
      </div>

      {ACTIVE_RUN_STATUSES.has(run.status) && run.progress && (
        <RunProgressBar progress={run.progress} className="mb-4" />
      )}

      <div className="flex gap-1 mb-4 border-b border-slate-200">
        <button
          type="button"
          onClick={() => setTab("overview")}
          className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
            tab === "overview"
              ? "border-concierge-600 text-concierge-700"
              : "border-transparent text-slate-500 hover:text-slate-700"
          }`}
        >
          Overview
        </button>
        <button
          type="button"
          onClick={() => setTab("env")}
          className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
            tab === "env"
              ? "border-concierge-600 text-concierge-700"
              : "border-transparent text-slate-500 hover:text-slate-700"
          }`}
        >
          Env
        </button>
        <button
          type="button"
          onClick={() => setTab("artifacts")}
          className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
            tab === "artifacts"
              ? "border-concierge-600 text-concierge-700"
              : "border-transparent text-slate-500 hover:text-slate-700"
          }`}
        >
          Artifacts
        </button>
        <button
          type="button"
          onClick={() => setTab("logs")}
          className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
            tab === "logs"
              ? "border-concierge-600 text-concierge-700"
              : "border-transparent text-slate-500 hover:text-slate-700"
          }`}
        >
          Logs
        </button>
      </div>

      {tab === "overview" && (
        <>
          {run.context && Object.keys(run.context).length > 0 && (
            <div className="bg-white rounded-lg border border-slate-200 p-4 mb-4">
              <h2 className="text-sm font-medium text-slate-700 mb-2">
                Context
              </h2>
              <pre className="text-xs bg-slate-50 rounded p-3 font-mono text-slate-600 overflow-x-auto">
                {JSON.stringify(run.context, null, 2)}
              </pre>
            </div>
          )}

          <div className="bg-white rounded-lg border border-slate-200">
            <div className="px-4 py-3 border-b border-slate-100">
              <h2 className="text-sm font-medium text-slate-700">
                Node Executions
              </h2>
            </div>
            <div className="divide-y divide-slate-100">
              {run.node_executions.map((ne) => {
                const canCancel =
                  ACTIVE_RUN_STATUSES.has(run.status) &&
                  CANCELLABLE_STEP_STATUSES.has(ne.status);
                const canRestart =
                  !ACTIVE_RUN_STATUSES.has(run.status) &&
                  RESTARTABLE_STEP_STATUSES.has(ne.status);
                return (
                  <div key={ne.id} className="px-4 py-3">
                    <div className="flex items-center justify-between gap-3">
                      <Link
                        to={`/runs/${id}/steps/${encodeURIComponent(ne.node_id)}`}
                        className="flex items-center gap-3 min-w-0 hover:text-concierge-700"
                      >
                        <NodeStatusBadge status={ne.status} />
                        <div className="min-w-0">
                          <span className="text-sm font-medium text-slate-800">
                            {ne.node_id}
                          </span>
                          <span className="text-xs text-slate-400 ml-2">
                            {ne.node_type}
                          </span>
                        </div>
                      </Link>
                      <div className="flex items-center gap-2 shrink-0">
                        {ne.duration_ms !== null && (
                          <span className="text-xs text-slate-500">
                            {ne.duration_ms}ms
                          </span>
                        )}
                        {canRestart && (
                          <button
                            type="button"
                            onClick={() => void restartStep(ne.node_id)}
                            disabled={restartingNodeId === ne.node_id}
                            className="text-xs border border-concierge-200 text-concierge-700 px-2 py-1 rounded flex items-center gap-1 hover:bg-concierge-50 disabled:opacity-50"
                          >
                            <RotateCcw className="w-3.5 h-3.5" />
                            {restartingNodeId === ne.node_id
                              ? "Restarting…"
                              : "Restart"}
                          </button>
                        )}
                        {canCancel && (
                          <button
                            type="button"
                            onClick={() => void cancelStep(ne.node_id)}
                            disabled={cancellingNodeId === ne.node_id}
                            className="text-xs border border-amber-200 text-amber-700 px-2 py-1 rounded flex items-center gap-1 hover:bg-amber-50 disabled:opacity-50"
                          >
                            <XCircle className="w-3.5 h-3.5" />
                            {cancellingNodeId === ne.node_id
                              ? "Cancelling…"
                              : "Cancel"}
                          </button>
                        )}
                        {ne.artifact_path && (
                          <button
                            type="button"
                            onClick={() => setTab("artifacts")}
                            className="text-xs text-concierge-600 hover:underline"
                          >
                            artifacts
                          </button>
                        )}
                      </div>
                    </div>
                    {ne.status === "running" && ne.progress && (
                      <RunProgressBar progress={ne.progress} compact />
                    )}
                    {ne.error_message &&
                      (() => {
                        const mixedReport = parseMixedShapeFromErrorMessage(
                          ne.error_message,
                        );
                        if (mixedReport) {
                          return (
                            <MixedShapeErrorPanel
                              report={mixedReport}
                              className="mt-2"
                            />
                          );
                        }
                        return (
                          <pre className="mt-2 text-xs bg-red-50 text-red-700 rounded p-2 font-mono overflow-x-auto whitespace-pre-wrap">
                            {ne.error_message}
                          </pre>
                        );
                      })()}
                  </div>
                );
              })}
            </div>
          </div>
        </>
      )}

      {tab === "env" && <RunEnvironmentPanel runId={id} />}

      {tab === "artifacts" && (
        <div className="bg-white rounded-lg border border-slate-200 p-4">
          <RunArtifactsPanel runId={id} />
        </div>
      )}

      {tab === "logs" && <RunLogsPanel runId={id} runStatus={run.status} />}
    </div>
  );
}
