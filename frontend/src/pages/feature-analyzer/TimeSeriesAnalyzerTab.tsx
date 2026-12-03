import { Save } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  api,
  FeaturePlan,
  FeatureStackSnapshot,
  TimeSeriesAnalyzerConfig,
  TimeSeriesAnalyzerPoint,
} from "../../api/client";
import PayloadFieldPicker from "../../components/analyzer/PayloadFieldPicker";
import TimeSeriesScatterChart from "../../components/time-series/TimeSeriesScatterChart";
import { ensureAdminKey, hasAdminKey } from "../../lib/adminKey";
import { parseFeatureStatistics } from "../../lib/featureStatistics";

interface PlanFeature {
  name: string;
  path: string;
}

function featuresFromPlan(plan: FeaturePlan | null): PlanFeature[] {
  if (!plan?.dsl) return [];
  const raw = plan.dsl.features;
  if (!Array.isArray(raw)) return [];
  return raw
    .filter(
      (f): f is { name: string; path: string } =>
        typeof f === "object" &&
        f !== null &&
        typeof (f as { name?: unknown }).name === "string" &&
        typeof (f as { path?: unknown }).path === "string",
    )
    .map((f) => ({ name: f.name, path: f.path }));
}

function featuresFromStack(stack: FeatureStackSnapshot | null): PlanFeature[] {
  if (!stack?.statistics) return [];
  return parseFeatureStatistics(stack.statistics).map((r) => ({
    name: r.name,
    path: r.path,
  }));
}

const EMPTY_CONFIG: TimeSeriesAnalyzerConfig = {
  timestamp_path: "$.updated_at",
  value_path: "$.value",
};

interface TimeSeriesAnalyzerTabProps {
  slug: string;
  plan: FeaturePlan | null;
  stack: FeatureStackSnapshot | null;
  keyPrefix: string;
  sampleSize: number;
}

export default function TimeSeriesAnalyzerTab({
  slug,
  plan,
  stack,
  keyPrefix,
  sampleSize,
}: TimeSeriesAnalyzerTabProps) {
  const [config, setConfig] = useState<TimeSeriesAnalyzerConfig>(EMPTY_CONFIG);
  const [savedConfig, setSavedConfig] =
    useState<TimeSeriesAnalyzerConfig>(EMPTY_CONFIG);
  const [points, setPoints] = useState<TimeSeriesAnalyzerPoint[]>([]);
  const [mapped, setMapped] = useState(0);
  const [skipped, setSkipped] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const featureOptions = useMemo(() => {
    const fromPlan = featuresFromPlan(plan);
    if (fromPlan.length > 0) return fromPlan;
    return featuresFromStack(stack);
  }, [plan, stack]);

  const loadPoints = useCallback(() => {
    if (!slug) return Promise.resolve();
    return api.signals
      .getTimeSeriesAnalyzerPoints(slug, {
        limit: sampleSize,
        key_prefix: keyPrefix.trim() || undefined,
      })
      .then((resp) => {
        setPoints(resp.points);
        setMapped(resp.mapped);
        setSkipped(resp.skipped);
      });
  }, [slug, sampleSize, keyPrefix]);

  useEffect(() => {
    if (!slug) return;
    setLoading(true);
    setError(null);
    api.signals
      .getTimeSeriesAnalyzerConfig(slug)
      .then((resp) => {
        setConfig(resp.config);
        setSavedConfig(resp.config);
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setLoading(false));
  }, [slug]);

  useEffect(() => {
    if (!slug) return;
    setError(null);
    loadPoints().catch((e) =>
      setError(e instanceof Error ? e.message : String(e)),
    );
  }, [slug, loadPoints]);

  const configDirty = JSON.stringify(config) !== JSON.stringify(savedConfig);

  const saveConfig = async () => {
    if (!slug) return;
    if (!hasAdminKey()) {
      const ok = await ensureAdminKey();
      if (!ok) return;
    }
    setSaving(true);
    setError(null);
    try {
      const resp = await api.signals.setTimeSeriesAnalyzerConfig(slug, config);
      setConfig(resp.config);
      setSavedConfig(resp.config);
      await loadPoints();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  const pickPath = (field: "timestamp" | "value", path: string) => {
    if (field === "timestamp") {
      setConfig((c) => ({
        ...c,
        timestamp_path: path,
        timestamp_feature: null,
      }));
    } else {
      setConfig((c) => ({
        ...c,
        value_path: path,
        value_feature: null,
      }));
    }
  };

  const selectFeature = (field: "timestamp" | "value", featureName: string) => {
    const feat = featureOptions.find((f) => f.name === featureName);
    if (!feat) return;
    if (field === "timestamp") {
      setConfig((c) => ({
        ...c,
        timestamp_path: feat.path,
        timestamp_feature: feat.name,
      }));
    } else {
      setConfig((c) => ({
        ...c,
        value_path: feat.path,
        value_feature: feat.name,
      }));
    }
  };

  if (loading) {
    return (
      <div className="text-slate-500 py-8 text-center">
        Loading time series config…
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error ? (
        <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          {error}
        </div>
      ) : null}

      <PayloadFieldPicker
        slug={slug}
        keyPrefix={keyPrefix}
        timestampPath={config.timestamp_path}
        valuePath={config.value_path}
        onPickTimestamp={(path) => pickPath("timestamp", path)}
        onPickValue={(path) => pickPath("value", path)}
      />

      <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900">Field paths</h2>

        {featureOptions.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-sm text-slate-600">
              Timestamp feature
              <select
                value={config.timestamp_feature ?? ""}
                onChange={(e) => selectFeature("timestamp", e.target.value)}
                className="mt-1 block w-full border border-slate-200 rounded-lg px-2 py-1.5 text-sm"
              >
                <option value="">— manual —</option>
                {featureOptions.map((f) => (
                  <option key={`ts-${f.name}`} value={f.name}>
                    {f.name} ({f.path})
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm text-slate-600">
              Value feature
              <select
                value={config.value_feature ?? ""}
                onChange={(e) => selectFeature("value", e.target.value)}
                className="mt-1 block w-full border border-slate-200 rounded-lg px-2 py-1.5 text-sm"
              >
                <option value="">— manual —</option>
                {featureOptions.map((f) => (
                  <option key={`val-${f.name}`} value={f.name}>
                    {f.name} ({f.path})
                  </option>
                ))}
              </select>
            </label>
          </div>
        ) : null}

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm text-slate-600">
            Timestamp path
            <input
              type="text"
              value={config.timestamp_path}
              onChange={(e) =>
                setConfig((c) => ({
                  ...c,
                  timestamp_path: e.target.value,
                  timestamp_feature: null,
                }))
              }
              placeholder="$.check_in_date"
              className="mt-1 block w-full font-mono text-xs border border-slate-200 rounded-lg px-2 py-1.5"
            />
          </label>
          <label className="text-sm text-slate-600">
            Value path
            <input
              type="text"
              value={config.value_path}
              onChange={(e) =>
                setConfig((c) => ({
                  ...c,
                  value_path: e.target.value,
                  value_feature: null,
                }))
              }
              placeholder="$.extracted_before_taxes_fees"
              className="mt-1 block w-full font-mono text-xs border border-slate-200 rounded-lg px-2 py-1.5"
            />
          </label>
        </div>

        <button
          type="button"
          disabled={!configDirty || saving}
          onClick={saveConfig}
          className="flex items-center gap-1 bg-concierge-600 text-white px-3 py-2 rounded-lg text-sm hover:bg-concierge-700 disabled:opacity-50"
        >
          <Save className="w-4 h-4" />
          {saving ? "Saving…" : "Save config"}
        </button>
      </section>

      <TimeSeriesScatterChart
        points={points}
        mapped={mapped}
        skipped={skipped}
      />
    </div>
  );
}
