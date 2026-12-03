import { ArrowLeft, Eye, RotateCcw, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  api,
  ArtifactContentResponse,
  ArtifactFileEntry,
  RunDetail as RunDetailType,
  RunLogLine,
  RunNodeEnvironment,
  NodeExecution,
} from "../api/client";
import MixedShapeErrorPanel from "../components/MixedShapeErrorPanel";
import NodeStatusBadge from "../components/NodeStatusBadge";
import RunProgressBar from "../components/RunProgressBar";
import { parseMixedShapeFromErrorMessage } from "../lib/mixedShapeError";

const ACTIVE_RUN_STATUSES = new Set(["pending", "running"]);
const ACTIVE_STEP_STATUSES = new Set(["pending", "running"]);
const CANCELLABLE_STEP_STATUSES = new Set(["pending", "running"]);
const RESTARTABLE_STEP_STATUSES = new Set(["cancelled", "failed", "skipped"]);

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDuration(ms: number | null): string {
  if (ms == null) return "—";
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

function logLevelClass(level: string): string {
  switch (level.toUpperCase()) {
    case "ERROR":
    case "CRITICAL":
      return "text-red-400";
    case "WARNING":
    case "WARN":
      return "text-amber-300";
    default:
      return "text-slate-300";
  }
}

function EnvVariableTable({
  environment,
}: {
  environment: RunNodeEnvironment;
}) {
  const configured = environment.variables.filter((v) => v.configured);
  if (configured.length === 0) {
    return <p className="text-sm text-slate-500">No configured variables.</p>;
  }
  return (
    <div className="divide-y divide-slate-100 border border-slate-200 rounded overflow-hidden">
      {configured.map((v) => (
        <div
          key={v.key}
          className="px-3 py-2 text-sm grid grid-cols-[1fr_auto] gap-x-4 gap-y-0.5 bg-white"
        >
          <span className="font-mono text-slate-700">{v.key}</span>
          <span className="text-slate-500 text-xs text-right">
            {v.source ?? "configured"}
          </span>
          <span className="col-span-2 font-mono text-xs text-slate-500 break-all">
            {v.is_secret ? (v.value_masked ?? "••••••") : (v.value ?? "—")}
          </span>
        </div>
      ))}
    </div>
  );
}

function StepArtifactBrowser({
  runId,
  nodeId,
}: {
  runId: string;
  nodeId: string;
}) {
  const [files, setFiles] = useState<ArtifactFileEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [preview, setPreview] = useState<ArtifactContentResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  useEffect(() => {
    api.runs
      .listStepArtifacts(runId, nodeId)
      .then((resp) => setFiles(resp.files))
      .catch(() => setFiles([]))
      .finally(() => setLoading(false));
  }, [runId, nodeId]);

  const loadPreview = useCallback(
    async (path: string) => {
      setPreviewLoading(true);
      try {
        const content = await api.runs.getStepArtifactContent(
          runId,
          nodeId,
          path,
        );
        setPreview(content);
      } catch {
        setPreview(null);
      } finally {
        setPreviewLoading(false);
      }
    },
    [runId, nodeId],
  );

  if (loading) {
    return <p className="text-sm text-slate-500">Loading artifacts...</p>;
  }
  if (files.length === 0) {
    return <p className="text-sm text-slate-500">No artifact files.</p>;
  }

  return (
    <div className="border border-slate-200 rounded-lg overflow-hidden">
      <div className="divide-y divide-slate-100">
        {files.map((f) => (
          <div
            key={f.path}
            className="px-4 py-2 flex items-center justify-between text-sm bg-white"
          >
            <div className="min-w-0">
              <p className="font-mono text-slate-700 truncate">{f.path}</p>
              <p className="text-xs text-slate-400">
                {formatBytes(f.size_bytes)}
              </p>
            </div>
            {f.previewable && (
              <button
                type="button"
                onClick={() => void loadPreview(f.path)}
                className="text-xs text-concierge-600 hover:text-concierge-800 flex items-center gap-1 shrink-0 ml-3"
              >
                <Eye className="w-3.5 h-3.5" />
                Preview
              </button>
            )}
          </div>
        ))}
      </div>
      {previewLoading && (
        <div className="px-4 py-3 text-xs text-slate-400 border-t border-slate-200">
          Loading preview...
        </div>
      )}
      {preview && !previewLoading && (
        <div className="border-t border-slate-200 p-4 bg-white">
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs font-mono text-slate-500">
              {preview.path}
              {preview.truncated && (
                <span className="text-amber-600 ml-2">(truncated)</span>
              )}
            </p>
            <button
              type="button"
              onClick={() => setPreview(null)}
              className="text-xs text-slate-400 hover:text-slate-600"
            >
              Close
            </button>
          </div>
          <pre className="text-xs font-mono text-slate-700 bg-slate-50 rounded p-3 overflow-auto max-h-96">
            {preview.content}
          </pre>
        </div>
      )}
    </div>
  );
}

export default function NodeStepDetail() {
  const { id: runId, nodeId } = useParams<{
    id: string;
    nodeId: string;
  }>();
  const [run, setRun] = useState<RunDetailType | null>(null);
  const [step, setStep] = useState<NodeExecution | null>(null);
  const [environment, setEnvironment] = useState<RunNodeEnvironment | null>(
    null,
  );
  const [logs, setLogs] = useState<RunLogLine[]>([]);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [restarting, setRestarting] = useState(false);

  const load = useCallback(async () => {
    if (!runId || !nodeId) return;
    const [runData, stepData, envData, logsData] = await Promise.all([
      api.runs.get(runId),
      api.runs.getStep(runId, nodeId),
      api.runs.getStepEnvironment(runId, nodeId).catch(() => null),
      api.runs.getStepLogs(runId, nodeId).catch(() => ({
        lines: [],
        next_after_seq: 0,
        has_more: false,
      })),
    ]);
    setRun(runData);
    setStep(stepData);
    setEnvironment(envData);
    setLogs(logsData.lines);
    setLoading(false);
  }, [runId, nodeId]);

  useEffect(() => {
    void load();
  }, [load]);

  const stepStatus = step?.status;

  useEffect(() => {
    if (!runId || !nodeId || !stepStatus) return;
    if (!ACTIVE_STEP_STATUSES.has(stepStatus)) return;
    const timer = window.setInterval(() => {
      void Promise.all([
        api.runs.getStep(runId, nodeId),
        api.runs.getStepLogs(runId, nodeId),
      ])
        .then(([stepData, logsData]) => {
          setStep(stepData);
          setLogs(logsData.lines);
        })
        .catch(() => undefined);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [runId, nodeId, stepStatus]);

  const cancelStep = async () => {
    if (!runId || !nodeId) return;
    setCancelling(true);
    try {
      const runData = await api.runs.cancelStep(runId, nodeId);
      setRun(runData);
      setStep(
        runData.node_executions.find((ne) => ne.node_id === nodeId) ?? null,
      );
    } finally {
      setCancelling(false);
    }
  };

  const restartStep = async () => {
    if (!runId || !nodeId) return;
    setRestarting(true);
    try {
      const runData = await api.runs.restartStep(runId, nodeId);
      setRun(runData);
      setStep(
        runData.node_executions.find((ne) => ne.node_id === nodeId) ?? null,
      );
    } finally {
      setRestarting(false);
    }
  };

  if (loading || !run || !step || !runId || !nodeId) {
    return <div className="text-slate-500 py-12 text-center">Loading...</div>;
  }

  const canCancel =
    ACTIVE_RUN_STATUSES.has(run.status) &&
    CANCELLABLE_STEP_STATUSES.has(step.status);
  const canRestart =
    !ACTIVE_RUN_STATUSES.has(run.status) &&
    RESTARTABLE_STEP_STATUSES.has(step.status);

  const mixedReport = step.error_message
    ? parseMixedShapeFromErrorMessage(step.error_message)
    : null;

  return (
    <div>
      <Link
        to={`/runs/${runId}`}
        className="text-sm text-slate-500 hover:text-concierge-600 flex items-center gap-1 mb-4"
      >
        <ArrowLeft className="w-4 h-4" /> Back to run
      </Link>

      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">
            {step.node_id}
          </h1>
          <p className="text-sm text-slate-500 mt-1">{run.pipeline_name}</p>
          <p className="text-xs font-mono text-slate-400 mt-1">
            {step.node_type}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {canRestart && (
            <button
              type="button"
              onClick={() => void restartStep()}
              disabled={restarting}
              className="text-xs border border-concierge-200 text-concierge-700 px-2 py-1 rounded flex items-center gap-1 hover:bg-concierge-50 disabled:opacity-50"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              {restarting ? "Restarting…" : "Restart"}
            </button>
          )}
          {canCancel && (
            <button
              type="button"
              onClick={() => void cancelStep()}
              disabled={cancelling}
              className="text-xs border border-amber-200 text-amber-700 px-2 py-1 rounded flex items-center gap-1 hover:bg-amber-50 disabled:opacity-50"
            >
              <XCircle className="w-3.5 h-3.5" />
              {cancelling ? "Cancelling…" : "Cancel"}
            </button>
          )}
          <NodeStatusBadge status={step.status} size="lg" />
        </div>
      </div>

      {step.status === "running" && step.progress && (
        <RunProgressBar progress={step.progress} className="mb-4" />
      )}

      <div className="space-y-4">
        <div className="bg-white border border-slate-200 rounded-lg p-4 text-sm text-slate-600">
          <h2 className="text-sm font-medium text-slate-700 mb-3">Overview</h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div>
              <p className="text-xs text-slate-500">Started</p>
              <p>
                {step.started_at
                  ? new Date(step.started_at).toLocaleString()
                  : "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Finished</p>
              <p>
                {step.finished_at
                  ? new Date(step.finished_at).toLocaleString()
                  : "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Duration</p>
              <p>{formatDuration(step.duration_ms)}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Execution ID</p>
              <p className="font-mono text-xs break-all">{step.id}</p>
            </div>
          </div>
          {step.artifact_path && (
            <p className="mt-3 text-xs font-mono text-slate-500 break-all">
              <span className="text-slate-400">Artifact:</span>{" "}
              {step.artifact_path}
            </p>
          )}
          {step.error_message &&
            (mixedReport ? (
              <MixedShapeErrorPanel report={mixedReport} className="mt-3" />
            ) : (
              <pre className="mt-3 text-xs bg-red-50 text-red-700 rounded p-2 font-mono overflow-x-auto whitespace-pre-wrap">
                {step.error_message}
              </pre>
            ))}
        </div>

        {environment && (
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <h2 className="text-sm font-medium text-slate-700 mb-3">
              Environment
            </h2>
            <div className="text-sm text-slate-600 mb-4 space-y-1">
              <p>
                <span className="text-slate-500">Node env:</span>{" "}
                {environment.profile_name ?? "—"}
              </p>
              <p>
                <span className="text-slate-500">LLM router ready:</span>{" "}
                {environment.llm_router_ready ? "yes" : "no"}
              </p>
            </div>
            {environment.warnings.length > 0 && (
              <ul className="mb-4 text-sm text-amber-700 space-y-1">
                {environment.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            )}
            <EnvVariableTable environment={environment} />
          </div>
        )}

        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <h2 className="text-sm font-medium text-slate-700 mb-3">Logs</h2>
          {logs.length === 0 ? (
            <p className="text-sm text-slate-500">No log lines yet.</p>
          ) : (
            <div className="bg-slate-950 rounded-lg p-3 overflow-auto max-h-96 font-mono text-xs">
              {logs.map((line) => (
                <div key={line.seq} className="flex gap-2 py-0.5">
                  <span className="text-slate-500 shrink-0">
                    {new Date(line.ts).toLocaleTimeString()}
                  </span>
                  <span
                    className={`shrink-0 w-12 ${logLevelClass(line.level)}`}
                  >
                    {line.level}
                  </span>
                  <span className="text-slate-300 break-all">
                    {line.message}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <h2 className="text-sm font-medium text-slate-700 mb-3">Artifacts</h2>
          <StepArtifactBrowser runId={runId} nodeId={nodeId} />
        </div>
      </div>
    </div>
  );
}
