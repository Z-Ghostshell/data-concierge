import { ArrowLeft, Check, Copy, Save } from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  api,
  NodeEnvDetail as NodeEnvDetailType,
  NodeEnvVariableItem,
} from "../api/client";
import { requireAdminKeyForMutation } from "../lib/adminKey";

/** Integration credential groups for /node-envs. Keep in sync with config_keys.py. */
const GROUPS: { title: string; keys: string[]; hint?: string }[] = [
  {
    title: "LLM router",
    keys: ["LLM_ROUTER_BASE_URL", "LLM_ROUTER_API_KEY"],
    hint: "Used by guided LLM crawls. Any OpenAI-compatible base URL works.",
  },
  {
    title: "Open-Meteo",
    keys: ["OPENMETEO_BASE_URL"],
    hint: "Default base URL: https://api.open-meteo.com. No API key required.",
  },
  {
    title: "OpenSky",
    keys: ["OPENSKY_USERNAME", "OPENSKY_PASSWORD", "OPENSKY_BASE_URL"],
    hint: "Optional account for the OpenSky Network arrivals feed.",
  },
  {
    title: "Parallel",
    keys: [
      "PARALLEL_API_KEY",
      "PARALLEL_PROCESSOR",
      "PARALLEL_API_TIMEOUT_SECONDS",
      "PARALLEL_MAX_PARALLEL",
    ],
  },
];

const KEY_LABELS: Record<string, string> = {
  LLM_ROUTER_BASE_URL: "Router base URL",
  LLM_ROUTER_API_KEY: "Router API key",
};

function labelForKey(key: string): string {
  return (
    KEY_LABELS[key] ??
    key
      .toLowerCase()
      .split("_")
      .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
      .join(" ")
  );
}

export default function NodeEnvDetail() {
  const { id } = useParams<{ id: string }>();
  const [profile, setProfile] = useState<NodeEnvDetailType | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!id) return;
    const p = await api.nodeEnvs.get(id);
    setProfile(p);
    const initial: Record<string, string> = {};
    for (const v of p.variables) {
      initial[v.key] = v.is_secret ? "" : v.value;
    }
    setDraft(initial);
    setLoading(false);
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!id || !profile) return;
    if (!requireAdminKeyForMutation()) return;

    const updates: { key: string; value: string }[] = [];
    for (const v of profile.variables) {
      const next = draft[v.key] ?? "";
      const prev = v.is_secret ? "" : v.value;
      if (next !== prev) {
        updates.push({ key: v.key, value: next });
      }
    }
    if (updates.length === 0) return;

    setSaving(true);
    setError(null);
    try {
      const updated = await api.nodeEnvs.updateVariables(id, updates);
      setProfile(updated);
      const nextDraft: Record<string, string> = {};
      for (const v of updated.variables) {
        nextDraft[v.key] = v.is_secret ? "" : v.value;
      }
      setDraft(nextDraft);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  const copyableValue = (v: NodeEnvVariableItem): string => {
    const draftValue = (draft[v.key] ?? "").trim();
    if (draftValue) return draftValue;
    return v.is_secret ? "" : v.value;
  };

  const copyValue = async (v: NodeEnvVariableItem) => {
    const text = copyableValue(v);
    if (!text) return;
    await navigator.clipboard.writeText(text);
    setCopiedKey(v.key);
    setTimeout(() => setCopiedKey(null), 1500);
  };

  const renderField = (v: NodeEnvVariableItem) => {
    const isSecret = v.is_secret;
    const placeholder = isSecret
      ? v.value_masked
        ? `Current: ${v.value_masked}`
        : "Not set"
      : undefined;
    const canCopy = copyableValue(v).length > 0;

    return (
      <div key={v.key}>
        <label className="block text-xs font-medium text-slate-600 mb-1">
          {labelForKey(v.key)}
          <span className="font-normal text-slate-400 font-mono">/{v.key}</span>
        </label>
        <div className="flex gap-2">
          <input
            type={isSecret ? "password" : "text"}
            value={draft[v.key] ?? ""}
            placeholder={placeholder}
            onChange={(e) =>
              setDraft((d) => ({ ...d, [v.key]: e.target.value }))
            }
            className="flex-1 min-w-0 border border-slate-200 rounded-lg px-3 py-2 text-sm font-mono"
          />
          <button
            type="button"
            onClick={() => copyValue(v)}
            disabled={!canCopy}
            title={
              canCopy
                ? "Copy value"
                : isSecret
                  ? "Secret value not available to copy"
                  : "Nothing to copy"
            }
            className="shrink-0 p-2 rounded-lg border border-slate-200 text-slate-500 hover:text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-slate-500"
          >
            {copiedKey === v.key ? (
              <Check className="w-4 h-4 text-green-600" />
            ) : (
              <Copy className="w-4 h-4" />
            )}
          </button>
        </div>
      </div>
    );
  };

  if (loading || !profile) {
    return (
      <div className="text-slate-500 py-12 text-center">Loading profile...</div>
    );
  }

  const varsByKey = Object.fromEntries(
    profile.variables.map((v) => [v.key, v]),
  );

  return (
    <div>
      <Link
        to="/node-envs"
        className="text-sm text-slate-500 hover:text-concierge-600 flex items-center gap-1 mb-4"
      >
        <ArrowLeft className="w-4 h-4" /> Back to profiles
      </Link>

      <h1 className="text-2xl font-semibold text-slate-900 mb-1">
        {profile.name}
      </h1>
      {profile.description && (
        <p className="text-sm text-slate-500 mb-4">{profile.description}</p>
      )}

      {error && (
        <div className="mb-4 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          {error}
        </div>
      )}

      <form onSubmit={onSubmit} className="space-y-6">
        {GROUPS.map((g) => (
          <div
            key={g.title}
            className="bg-white rounded-lg border border-slate-200 p-4"
          >
            <h2
              className={`text-sm font-medium text-slate-700 ${g.hint ? "mb-1" : "mb-4"}`}
            >
              {g.title}
            </h2>
            {g.hint && <p className="text-xs text-slate-500 mb-4">{g.hint}</p>}
            <div className="grid gap-4 sm:grid-cols-2">
              {g.keys.map((key) => {
                const v = varsByKey[key];
                return v ? renderField(v) : null;
              })}
            </div>
          </div>
        ))}

        <button
          type="submit"
          disabled={saving}
          className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-concierge-600 text-white hover:bg-concierge-700 disabled:opacity-50 text-sm font-medium"
        >
          <Save className="w-4 h-4" />
          {saving ? "Saving..." : "Save changes"}
        </button>
      </form>
    </div>
  );
}
