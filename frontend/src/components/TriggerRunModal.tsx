import { useEffect, useMemo, useState } from "react";
import type { PipelineDetail } from "../api/client";
import { defaultRunContext } from "../lib/runContextDefaults";
import {
  analyzeBindings,
  buildContextFields,
  contextToFormValues,
  defaultNodeEnvSelection,
  formValuesToContext,
  loadStoredContext,
  saveStoredContext,
  saveStoredNodeEnv,
  schemaDefaultsToContext,
} from "../lib/pipelineContext";
import NodeEnvSelector from "./NodeEnvSelector";
import RunParametersForm from "./RunParametersForm";

type Props = {
  pipeline: PipelineDetail;
  nodeEnvNames: string[];
  open: boolean;
  onClose: () => void;
  onSubmit: (
    context: Record<string, unknown>,
    nodeEnv: string | null,
  ) => Promise<void>;
  initialContext?: Record<string, unknown>;
};

export default function TriggerRunModal({
  pipeline,
  nodeEnvNames,
  open,
  onClose,
  onSubmit,
  initialContext,
}: Props) {
  const fields = useMemo(() => buildContextFields(pipeline), [pipeline]);
  const [form, setForm] = useState<Record<string, string>>({});
  const [selectedNodeEnv, setSelectedNodeEnv] = useState<string | null>(null);
  const [showJson, setShowJson] = useState(false);
  const [jsonText, setJsonText] = useState("{}");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    const base =
      initialContext ??
      loadStoredContext(pipeline.id) ??
      defaultRunContext(pipeline);
    const withDefaults = {
      ...schemaDefaultsToContext(fields),
      ...base,
    };
    const ctxForm = contextToFormValues(fields, withDefaults);
    setForm(ctxForm);
    setSelectedNodeEnv(defaultNodeEnvSelection(pipeline));
    setJsonText(JSON.stringify(formValuesToContext(fields, ctxForm), null, 2));
    setError(null);
    setShowJson(false);
  }, [open, pipeline, fields, initialContext]);

  const setNodeEnv = (name: string | null) => {
    setSelectedNodeEnv(name);
    saveStoredNodeEnv(pipeline.id, name);
  };

  const context = useMemo(
    () => (showJson ? null : formValuesToContext(fields, form)),
    [showJson, fields, form],
  );

  const issues = useMemo(() => {
    if (showJson) {
      try {
        const parsed = JSON.parse(jsonText) as Record<string, unknown>;
        return analyzeBindings(pipeline, parsed, nodeEnvNames, selectedNodeEnv);
      } catch {
        return [];
      }
    }
    return analyzeBindings(
      pipeline,
      context ?? {},
      nodeEnvNames,
      selectedNodeEnv,
    );
  }, [showJson, jsonText, context, pipeline, nodeEnvNames, selectedNodeEnv]);

  const hasBlockingIssues = issues.some(
    (i) => i.kind === "missing_required" || i.kind === "node_env_missing",
  );

  const setField = (key: string, value: string) => {
    setForm((prev) => {
      const next = { ...prev, [key]: value };
      const ctx = formValuesToContext(fields, next);
      setJsonText(JSON.stringify(ctx, null, 2));
      saveStoredContext(pipeline.id, ctx);
      return next;
    });
  };

  if (!open) return null;

  const handleSubmit = async () => {
    let ctx: Record<string, unknown>;
    if (showJson) {
      try {
        ctx = JSON.parse(jsonText) as Record<string, unknown>;
      } catch {
        setError("Invalid JSON");
        return;
      }
    } else {
      ctx = formValuesToContext(fields, form);
    }

    const submitIssues = analyzeBindings(
      pipeline,
      ctx,
      nodeEnvNames,
      selectedNodeEnv,
    );
    if (
      submitIssues.some(
        (i) => i.kind === "missing_required" || i.kind === "node_env_missing",
      )
    ) {
      setError("Fix parameter binding issues before starting the run.");
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      saveStoredContext(pipeline.id, ctx);
      await onSubmit(ctx, selectedNodeEnv);
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="bg-white rounded-lg shadow-lg max-w-xl w-full max-h-[90vh] flex flex-col">
        <div className="shrink-0 border-b border-slate-200 px-5 py-4">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <h2 className="text-lg font-semibold text-slate-900">
                Trigger run
              </h2>
              <p className="text-sm text-slate-500 mt-0.5">
                Pipeline <span className="font-mono">{pipeline.name}</span>
              </p>
            </div>
            <div className="flex shrink-0 gap-2">
              <button
                type="button"
                onClick={onClose}
                className="px-3 py-1.5 text-sm rounded-lg border border-slate-200 text-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSubmit}
                disabled={submitting || hasBlockingIssues}
                className="px-3 py-1.5 text-sm rounded-lg bg-concierge-600 text-white disabled:opacity-50"
                title={
                  hasBlockingIssues
                    ? "Required parameters or node environment must be configured"
                    : undefined
                }
              >
                {submitting ? "Starting…" : "Start run"}
              </button>
            </div>
          </div>
          {error && <p className="text-sm text-red-600 mt-2">{error}</p>}
          <button
            type="button"
            className="text-xs text-concierge-600 hover:underline mt-2"
            onClick={() => setShowJson((v) => !v)}
          >
            {showJson ? "Use parameter form" : "Advanced JSON editor"}
          </button>
        </div>

        <div className="overflow-y-auto flex-1 px-5 py-4">
          <NodeEnvSelector
            pipeline={pipeline}
            nodeEnvNames={nodeEnvNames}
            value={selectedNodeEnv}
            onChange={setNodeEnv}
          />

          {!showJson ? (
            <RunParametersForm
              fields={fields}
              form={form}
              onChange={setField}
              issues={issues}
            />
          ) : (
            <textarea
              className="w-full h-48 font-mono text-xs border border-slate-200 rounded-lg p-3 mt-2"
              value={jsonText}
              onChange={(e) => setJsonText(e.target.value)}
              spellCheck={false}
            />
          )}
        </div>
      </div>
    </div>
  );
}
