import {
  isStructuredArrayValue,
  type BindingIssue,
  type ContextFieldMeta,
} from "../lib/pipelineContext";

type Props = {
  fields: ContextFieldMeta[];
  form: Record<string, string>;
  onChange: (key: string, value: string) => void;
  issues: BindingIssue[];
};

function labelFor(key: string): string {
  return key.replace(/_/g, " ");
}

function isStructuredArrayField(f: ContextFieldMeta, value: string): boolean {
  if (f.type !== "array") return false;
  if (value.trim().startsWith("[")) return true;
  if (f.default?.trim().startsWith("[")) return true;
  try {
    if (f.default) {
      const parsed = JSON.parse(f.default) as unknown;
      return isStructuredArrayValue(parsed);
    }
  } catch {
    /* ignore */
  }
  return false;
}

function fieldHelp(f: ContextFieldMeta, value: string): string | undefined {
  if (f.description) return f.description;
  if (f.type === "array" && isStructuredArrayField(f, value)) {
    return "JSON array of objects. Edit as pretty-printed JSON; saved to run context unchanged.";
  }
  if (f.key === "crawl_edges") {
    return "One seed URL per line (or a JSON array).";
  }
  if (f.key === "extraction_spec_path") {
    return "Path under crawler_specs/ in the repo or container.";
  }
  if (f.referencedByNodes.length) {
    return `Bound in nodes: ${f.referencedByNodes.join(", ")}`;
  }
  return undefined;
}

function fieldPlaceholder(f: ContextFieldMeta): string | undefined {
  if (f.placeholder) return f.placeholder;
  if (f.type === "array") {
    return '{\n  "name": "HN AI agents",\n  "url": "https://hnrss.org/newest?q=ai+agent",\n  "max_items": 10\n}\nhttps://www.reddit.com/r/startups/new/.rss';
  }
  return undefined;
}

function textareaRows(f: ContextFieldMeta, value: string): number {
  if (f.type === "object") return 8;
  if (f.type === "array" && isStructuredArrayField(f, value)) return 14;
  return 4;
}

export default function RunParametersForm({
  fields,
  form,
  onChange,
  issues,
}: Props) {
  if (fields.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        This pipeline has no context_schema or ctx bindings. Trigger runs with
        an empty context unless you use Advanced JSON.
      </p>
    );
  }

  const issueKeys = new Set(
    issues
      .filter((i) => i.kind !== "node_env_missing")
      .flatMap((i) => {
        const m = i.message.match(/"([^"]+)"/);
        return m ? [m[1]] : [];
      }),
  );

  return (
    <div className="space-y-4">
      {issues.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900 space-y-1">
          <p className="font-medium">Parameter binding notices</p>
          <ul className="list-disc list-inside text-xs space-y-0.5">
            {issues.map((issue, i) => (
              <li key={i}>{issue.message}</li>
            ))}
          </ul>
        </div>
      )}

      {fields.map((f) => {
        const value = form[f.key] ?? "";
        const help = fieldHelp(f, value);
        const placeholder = fieldPlaceholder(f);
        const hasIssue = issueKeys.has(f.key);
        const multiline = f.type === "array" || f.type === "object";

        return (
          <div key={f.key}>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              {labelFor(f.key)}
              {f.required && (
                <span className="text-red-600 ml-1" title="Required">
                  *
                </span>
              )}
              <span className="text-slate-400 font-normal ml-2 font-mono text-[10px]">
                {f.type}
                {isStructuredArrayField(f, value) ? " · json" : ""}
              </span>
            </label>
            {multiline ? (
              <textarea
                rows={textareaRows(f, value)}
                value={value}
                onChange={(e) => onChange(f.key, e.target.value)}
                className={`w-full font-mono text-xs border rounded-lg p-2 ${
                  hasIssue ? "border-amber-400" : "border-slate-200"
                }`}
                placeholder={placeholder}
                spellCheck={false}
              />
            ) : f.type === "boolean" ? (
              <select
                value={value}
                onChange={(e) => onChange(f.key, e.target.value)}
                className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
              >
                <option value="">—</option>
                <option value="true">true</option>
                <option value="false">false</option>
              </select>
            ) : (
              <input
                type={
                  f.type === "number" || f.type === "integer"
                    ? "number"
                    : "text"
                }
                value={value}
                onChange={(e) => onChange(f.key, e.target.value)}
                className={`w-full font-mono text-sm border rounded-lg px-3 py-2 ${
                  hasIssue ? "border-amber-400" : "border-slate-200"
                }`}
                placeholder={placeholder}
              />
            )}
            {help && <p className="text-[11px] text-slate-500 mt-1">{help}</p>}
          </div>
        );
      })}
    </div>
  );
}
