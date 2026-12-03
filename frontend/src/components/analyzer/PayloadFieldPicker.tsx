import { useEffect, useMemo, useState } from "react";
import { api } from "../../api/client";
import {
  flattenPayloadFields,
  formatSampleValue,
  type PayloadFieldOption,
} from "../../lib/payloadFieldPaths";

interface PayloadFieldPickerProps {
  slug: string;
  keyPrefix?: string;
  timestampPath?: string;
  valuePath?: string;
  onPickTimestamp: (path: string) => void;
  onPickValue: (path: string) => void;
}

function fieldHint(field: PayloadFieldOption): string | null {
  const key = field.key.toLowerCase();
  if (
    field.valueType === "string" &&
    (key.includes("date") ||
      key.includes("time") ||
      key.includes("at") ||
      /^\d{4}-\d{2}-\d{2}/.test(String(field.value)))
  ) {
    return "timestamp";
  }
  if (field.valueType === "number") return "value";
  return null;
}

export default function PayloadFieldPicker({
  slug,
  keyPrefix,
  timestampPath,
  valuePath,
  onPickTimestamp,
  onPickValue,
}: PayloadFieldPickerProps) {
  const [sampleKey, setSampleKey] = useState<string | null>(null);
  const [fields, setFields] = useState<PayloadFieldOption[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    if (!slug) return;
    setLoading(true);
    setError(null);
    api.signals
      .listRows(slug, {
        limit: 1,
        key_prefix: keyPrefix?.trim() || undefined,
      })
      .then((page) => {
        const row = page.items[0];
        if (!row) {
          setSampleKey(null);
          setFields([]);
          return;
        }
        setSampleKey(row.signal_key);
        setFields(flattenPayloadFields(row.payload));
      })
      .catch((e) => {
        setSampleKey(null);
        setFields([]);
        setError(e instanceof Error ? e.message : String(e));
      })
      .finally(() => setLoading(false));
  }, [slug, keyPrefix]);

  const visibleFields = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return fields;
    return fields.filter(
      (f) =>
        f.key.toLowerCase().includes(q) ||
        f.path.toLowerCase().includes(q) ||
        formatSampleValue(f.value).toLowerCase().includes(q),
    );
  }, [fields, filter]);

  return (
    <section className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Pick from sample record
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Loads one row from the current sample filter and lists primitive
            payload fields as JSONPaths.
          </p>
        </div>
        {sampleKey ? (
          <span className="font-mono text-xs text-slate-500 break-all max-w-md text-right">
            {sampleKey}
          </span>
        ) : null}
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading sample record…</p>
      ) : error ? (
        <p className="text-sm text-red-600">{error}</p>
      ) : fields.length === 0 ? (
        <p className="text-sm text-slate-500">
          No rows found for this entity
          {keyPrefix ? ` with prefix ${keyPrefix}` : ""}.
        </p>
      ) : (
        <>
          <input
            type="search"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Filter fields…"
            className="block w-full border border-slate-200 rounded-lg px-2 py-1.5 text-sm bg-white"
          />
          <div className="max-h-64 overflow-y-auto rounded-lg border border-slate-200 bg-white">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-slate-100 text-left text-xs text-slate-600">
                <tr>
                  <th className="px-3 py-2 font-medium">Path</th>
                  <th className="px-3 py-2 font-medium">Sample</th>
                  <th className="px-3 py-2 font-medium w-40">Use as</th>
                </tr>
              </thead>
              <tbody>
                {visibleFields.map((field) => {
                  const hint = fieldHint(field);
                  const isTimestamp = field.path === timestampPath;
                  const isValue = field.path === valuePath;
                  return (
                    <tr
                      key={field.path}
                      className={`border-t border-slate-100 ${
                        isTimestamp || isValue ? "bg-sky-50" : ""
                      }`}
                    >
                      <td className="px-3 py-2 align-top">
                        <div className="font-mono text-xs text-slate-800">
                          {field.path}
                        </div>
                        {hint ? (
                          <div className="text-[10px] uppercase tracking-wide text-slate-400 mt-0.5">
                            likely {hint}
                          </div>
                        ) : null}
                      </td>
                      <td className="px-3 py-2 align-top text-slate-600 break-all">
                        {formatSampleValue(field.value)}
                      </td>
                      <td className="px-3 py-2 align-top">
                        <div className="flex flex-wrap gap-1">
                          <button
                            type="button"
                            onClick={() => onPickTimestamp(field.path)}
                            className={`px-2 py-0.5 rounded text-xs border ${
                              isTimestamp
                                ? "bg-concierge-600 text-white border-concierge-600"
                                : "bg-white text-slate-700 border-slate-200 hover:border-concierge-400"
                            }`}
                          >
                            Time
                          </button>
                          <button
                            type="button"
                            onClick={() => onPickValue(field.path)}
                            className={`px-2 py-0.5 rounded text-xs border ${
                              isValue
                                ? "bg-concierge-600 text-white border-concierge-600"
                                : "bg-white text-slate-700 border-slate-200 hover:border-concierge-400"
                            }`}
                          >
                            Value
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {visibleFields.length === 0 ? (
              <p className="text-sm text-slate-500 px-3 py-4 text-center">
                No fields match your filter.
              </p>
            ) : null}
          </div>
        </>
      )}
    </section>
  );
}
