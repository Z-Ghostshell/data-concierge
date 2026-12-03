import type { PipelineDetail } from "../api/client";

const CTX_REF_RE = /\{\{\s*ctx\.(\w+)\s*\}\}/g;

export interface ContextFieldMeta {
  key: string;
  type: string;
  required: boolean;
  description?: string;
  placeholder?: string;
  default?: string;
  referencedByNodes: string[];
}

/** All `{{ ctx.key }}` references in pipeline node params. */
export function extractCtxKeysFromParams(
  nodes: PipelineDetail["definition"]["nodes"],
): Map<string, string[]> {
  const map = new Map<string, string[]>();

  const visit = (value: unknown, nodeId: string) => {
    if (typeof value === "string") {
      for (const m of value.matchAll(CTX_REF_RE)) {
        const key = m[1];
        const list = map.get(key) ?? [];
        if (!list.includes(nodeId)) list.push(nodeId);
        map.set(key, list);
      }
    } else if (Array.isArray(value)) {
      value.forEach((v) => visit(v, nodeId));
    } else if (value && typeof value === "object") {
      Object.values(value as Record<string, unknown>).forEach((v) =>
        visit(v, nodeId),
      );
    }
  };

  for (const n of nodes) {
    visit(n.params, n.id);
  }
  return map;
}

export function parseContextSchema(
  schema: Record<string, unknown> | null | undefined,
): Record<
  string,
  {
    type: string;
    required: boolean;
    description?: string;
    placeholder?: string;
    default?: string;
  }
> {
  if (!schema) return {};
  const out: Record<
    string,
    {
      type: string;
      required: boolean;
      description?: string;
      placeholder?: string;
      default?: string;
    }
  > = {};
  for (const [key, raw] of Object.entries(schema)) {
    if (raw && typeof raw === "object" && !Array.isArray(raw)) {
      const spec = raw as Record<string, unknown>;
      const field: {
        type: string;
        required: boolean;
        description?: string;
        placeholder?: string;
        default?: string;
      } = {
        type: String(spec.type ?? "string"),
        required: Boolean(spec.required),
      };
      if (typeof spec.description === "string" && spec.description.trim()) {
        field.description = spec.description.trim();
      }
      if (typeof spec.placeholder === "string" && spec.placeholder.trim()) {
        field.placeholder = spec.placeholder;
      }
      if (spec.default !== undefined && spec.default !== null) {
        if (typeof spec.default === "object") {
          field.default = JSON.stringify(spec.default, null, 2);
        } else {
          field.default = String(spec.default);
        }
      }
      out[key] = field;
    }
  }
  return out;
}

/** Merge schema fields with any ctx keys referenced in node params. */
export function buildContextFields(
  pipeline: PipelineDetail,
): ContextFieldMeta[] {
  const schema = parseContextSchema(pipeline.context_schema);
  const fromParams = extractCtxKeysFromParams(pipeline.definition.nodes);
  const keys = new Set([...Object.keys(schema), ...fromParams.keys()]);

  return [...keys].sort().map((key) => ({
    key,
    type: schema[key]?.type ?? (key === "crawl_edges" ? "array" : "string"),
    required: schema[key]?.required ?? fromParams.has(key),
    description: schema[key]?.description,
    placeholder: schema[key]?.placeholder,
    default: schema[key]?.default,
    referencedByNodes: fromParams.get(key) ?? [],
  }));
}

export type BindingIssue = {
  kind: "unbound_node_param" | "missing_required" | "node_env_missing";
  message: string;
};

/** Effective default profile for a run (trigger override or pipeline YAML). */
export function effectiveDefaultNodeEnv(
  pipeline: PipelineDetail,
  runNodeEnv: string | null | undefined,
): string | null {
  const picked = runNodeEnv?.trim();
  if (picked) return picked;
  return pipeline.definition.default_node_env?.trim() || null;
}

export function analyzeBindings(
  pipeline: PipelineDetail,
  values: Record<string, unknown>,
  nodeEnvNames: string[],
  runNodeEnv?: string | null,
): BindingIssue[] {
  const issues: BindingIssue[] = [];
  const schema = parseContextSchema(pipeline.context_schema);
  const fromParams = extractCtxKeysFromParams(pipeline.definition.nodes);
  const fields = buildContextFields(pipeline);
  const defaults = schemaDefaultsToContext(fields);
  const effective = { ...defaults, ...values };

  for (const [key, nodeIds] of fromParams) {
    if (!(key in schema)) {
      issues.push({
        kind: "unbound_node_param",
        message: `Node parameter {{ ctx.${key} }} is used by ${nodeIds.join(", ")} but is not declared in context_schema.`,
      });
    }
  }

  for (const [key, spec] of Object.entries(schema)) {
    if (!spec.required) continue;
    if (!hasValue(effective[key])) {
      const nodes = fromParams.get(key);
      const suffix = nodes?.length
        ? ` (bound from nodes: ${nodes.join(", ")})`
        : "";
      issues.push({
        kind: "missing_required",
        message: `Required run parameter "${key}" is not set${suffix}.`,
      });
    }
  }

  const envName = effectiveDefaultNodeEnv(pipeline, runNodeEnv);
  if (envName && !nodeEnvNames.includes(envName)) {
    issues.push({
      kind: "node_env_missing",
      message: `Node environment profile "${envName}" is not bound (no profile with this name). Create it under Node Environments.`,
    });
  }

  return issues;
}

function hasValue(v: unknown): boolean {
  if (v === undefined || v === null) return false;
  if (typeof v === "string") return v.trim().length > 0;
  if (Array.isArray(v)) return v.length > 0;
  return true;
}

function isPrimitiveArrayItem(v: unknown): boolean {
  return (
    v === null ||
    typeof v === "string" ||
    typeof v === "number" ||
    typeof v === "boolean"
  );
}

/** Simple string lists use one value per line; object arrays use pretty JSON. */
export function isStructuredArrayValue(v: unknown): boolean {
  if (!Array.isArray(v)) return false;
  return v.some((item) => !isPrimitiveArrayItem(item));
}

export function arrayValueToFormString(v: unknown[]): string {
  if (v.length === 0) return "";
  if (isStructuredArrayValue(v)) {
    return JSON.stringify(v, null, 2);
  }
  return v.map(String).join("\n");
}

function parseArrayFormString(raw: string): unknown {
  const trimmed = raw.trim();
  if (!trimmed) return [];
  if (trimmed.startsWith("[")) {
    try {
      return JSON.parse(trimmed);
    } catch {
      // Fall through to line-based parsing for malformed JSON.
    }
  }
  return trimmed
    .split(/\n/)
    .map((s) => s.trim())
    .filter(Boolean);
}

/** Repair arrays saved while the UI coerced objects to "[object Object]" strings. */
function healStoredArrayValue(v: unknown, field: ContextFieldMeta): unknown {
  if (!Array.isArray(v)) return v;
  if (!v.every((item) => item === "[object Object]")) return v;
  if (!field.default?.trim()) return v;
  try {
    return JSON.parse(field.default);
  } catch {
    return v;
  }
}

export function storageKeyForPipeline(pipelineId: string): string {
  return `dc-run-context-${pipelineId}`;
}

export function storageKeyForNodeEnv(pipelineId: string): string {
  return `dc-run-node-env-${pipelineId}`;
}

export function loadStoredNodeEnv(pipelineId: string): string | null {
  try {
    const raw = localStorage.getItem(storageKeyForNodeEnv(pipelineId));
    if (raw === null) return null;
    const trimmed = raw.trim();
    return trimmed || null;
  } catch {
    return null;
  }
}

export function saveStoredNodeEnv(
  pipelineId: string,
  nodeEnv: string | null,
): void {
  if (!nodeEnv?.trim()) {
    localStorage.removeItem(storageKeyForNodeEnv(pipelineId));
    return;
  }
  localStorage.setItem(storageKeyForNodeEnv(pipelineId), nodeEnv.trim());
}

export function defaultNodeEnvSelection(
  pipeline: PipelineDetail,
): string | null {
  return (
    loadStoredNodeEnv(pipeline.id) ??
    pipeline.definition.default_node_env?.trim() ??
    null
  );
}

export function loadStoredContext(
  pipelineId: string,
): Record<string, unknown> | null {
  try {
    const raw = localStorage.getItem(storageKeyForPipeline(pipelineId));
    if (!raw) return null;
    return JSON.parse(raw) as Record<string, unknown>;
  } catch {
    return null;
  }
}

export function saveStoredContext(
  pipelineId: string,
  values: Record<string, unknown>,
): void {
  localStorage.setItem(
    storageKeyForPipeline(pipelineId),
    JSON.stringify(values, null, 2),
  );
}

/** Coerce schema default strings to JSON-safe run context. */
export function schemaDefaultsToContext(
  fields: ContextFieldMeta[],
): Record<string, unknown> {
  const form: Record<string, string> = {};
  for (const f of fields) {
    if (f.default !== undefined && f.default.trim() !== "") {
      form[f.key] = f.default;
    }
  }
  return formValuesToContext(fields, form);
}

/** Coerce form state to JSON-safe run context. */
export function formValuesToContext(
  fields: ContextFieldMeta[],
  form: Record<string, string>,
): Record<string, unknown> {
  const ctx: Record<string, unknown> = {};
  for (const f of fields) {
    const raw = form[f.key];
    if (raw === undefined || raw.trim() === "") continue;

    if (f.type === "array") {
      ctx[f.key] = parseArrayFormString(raw);
    } else if (f.type === "integer") {
      ctx[f.key] = parseInt(raw, 10);
    } else if (f.type === "number") {
      ctx[f.key] = parseFloat(raw);
    } else if (f.type === "boolean") {
      ctx[f.key] = raw === "true" || raw === "1";
    } else if (f.type === "object") {
      const trimmed = raw.trim();
      if (trimmed.startsWith("{")) {
        try {
          ctx[f.key] = JSON.parse(trimmed);
        } catch {
          ctx[f.key] = raw;
        }
      } else {
        ctx[f.key] = raw;
      }
    } else {
      ctx[f.key] = raw;
    }
  }
  return ctx;
}

export function contextToFormValues(
  fields: ContextFieldMeta[],
  ctx: Record<string, unknown>,
): Record<string, string> {
  const form: Record<string, string> = {};
  for (const f of fields) {
    const v = healStoredArrayValue(ctx[f.key], f);
    if (v === undefined || v === null) {
      form[f.key] = "";
      continue;
    }
    if (f.type === "array" && Array.isArray(v)) {
      form[f.key] = arrayValueToFormString(v);
    } else if (typeof v === "object") {
      form[f.key] = JSON.stringify(v, null, 2);
    } else {
      form[f.key] = String(v);
    }
  }
  return form;
}
