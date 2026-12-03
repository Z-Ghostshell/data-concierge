import { useEffect, useMemo, useState } from "react";
import type { PipelineDetail } from "../api/client";
import { defaultRunContext } from "../lib/runContextDefaults";
import {
  analyzeBindings,
  buildContextFields,
  contextToFormValues,
  formValuesToContext,
  loadStoredContext,
  saveStoredContext,
  schemaDefaultsToContext,
} from "../lib/pipelineContext";

export function useRunParameters(
  pipeline: PipelineDetail,
  nodeEnvNames: string[],
) {
  const fields = useMemo(() => buildContextFields(pipeline), [pipeline]);

  const [form, setForm] = useState<Record<string, string>>({});

  useEffect(() => {
    const stored = loadStoredContext(pipeline.id);
    const base = stored ?? defaultRunContext(pipeline);
    const withDefaults = {
      ...schemaDefaultsToContext(fields),
      ...base,
    };
    setForm(contextToFormValues(fields, withDefaults));
  }, [pipeline, fields]);

  const context = useMemo(
    () => formValuesToContext(fields, form),
    [fields, form],
  );

  const issues = useMemo(
    () => analyzeBindings(pipeline, context, nodeEnvNames),
    [pipeline, context, nodeEnvNames],
  );

  const setField = (key: string, value: string) => {
    setForm((prev) => {
      const next = { ...prev, [key]: value };
      const ctx = formValuesToContext(fields, next);
      saveStoredContext(pipeline.id, ctx);
      return next;
    });
  };

  const hasBlockingIssues = issues.some(
    (i) => i.kind === "missing_required" || i.kind === "node_env_missing",
  );

  return { fields, form, setField, context, issues, hasBlockingIssues };
}
