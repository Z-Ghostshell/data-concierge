import { Save } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  api,
  FeaturePlan,
  FeatureStackSnapshot,
  GeoAnalyzerConfig,
  GeoAnalyzerPoint,
} from "../../api/client";
import GeoAnalyzerMap from "../../components/geo/GeoAnalyzerMap";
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

const EMPTY_CONFIG: GeoAnalyzerConfig = {
  latitude_path: "$.latitude",
  longitude_path: "$.longitude",
  label_path: "$.name",
};

interface GeoAnalyzerTabProps {
  slug: string;
  plan: FeaturePlan | null;
  stack: FeatureStackSnapshot | null;
  keyPrefix: string;
  sampleSize: number;
}

export default function GeoAnalyzerTab({
  slug,
  plan,
  stack,
  keyPrefix,
  sampleSize,
}: GeoAnalyzerTabProps) {
  const [config, setConfig] = useState<GeoAnalyzerConfig>(EMPTY_CONFIG);
  const [savedConfig, setSavedConfig] =
    useState<GeoAnalyzerConfig>(EMPTY_CONFIG);
  const [points, setPoints] = useState<GeoAnalyzerPoint[]>([]);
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
      .getGeoAnalyzerPoints(slug, {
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
      .getGeoAnalyzerConfig(slug)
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
      const resp = await api.signals.setGeoAnalyzerConfig(slug, config);
      setConfig(resp.config);
      setSavedConfig(resp.config);
      await loadPoints();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  const selectFeature = (
    field: "latitude" | "longitude" | "label",
    featureName: string,
  ) => {
    const feat = featureOptions.find((f) => f.name === featureName);
    if (!feat) return;
    if (field === "latitude") {
      setConfig((c) => ({
        ...c,
        latitude_path: feat.path,
        latitude_feature: feat.name,
      }));
    } else if (field === "longitude") {
      setConfig((c) => ({
        ...c,
        longitude_path: feat.path,
        longitude_feature: feat.name,
      }));
    } else {
      setConfig((c) => ({
        ...c,
        label_path: feat.path,
        label_feature: feat.name,
      }));
    }
  };

  if (loading) {
    return (
      <div className="text-slate-500 py-8 text-center">Loading geo config…</div>
    );
  }

  return (
    <div className="space-y-6">
      {error ? (
        <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          {error}
        </div>
      ) : null}

      <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900">
          Coordinate paths
        </h2>

        {featureOptions.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-3">
            <label className="text-sm text-slate-600">
              Latitude feature
              <select
                value={config.latitude_feature ?? ""}
                onChange={(e) => selectFeature("latitude", e.target.value)}
                className="mt-1 block w-full border border-slate-200 rounded-lg px-2 py-1.5 text-sm"
              >
                <option value="">— manual —</option>
                {featureOptions.map((f) => (
                  <option key={`lat-${f.name}`} value={f.name}>
                    {f.name} ({f.path})
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm text-slate-600">
              Longitude feature
              <select
                value={config.longitude_feature ?? ""}
                onChange={(e) => selectFeature("longitude", e.target.value)}
                className="mt-1 block w-full border border-slate-200 rounded-lg px-2 py-1.5 text-sm"
              >
                <option value="">— manual —</option>
                {featureOptions.map((f) => (
                  <option key={`lng-${f.name}`} value={f.name}>
                    {f.name} ({f.path})
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm text-slate-600">
              Label feature
              <select
                value={config.label_feature ?? ""}
                onChange={(e) => selectFeature("label", e.target.value)}
                className="mt-1 block w-full border border-slate-200 rounded-lg px-2 py-1.5 text-sm"
              >
                <option value="">— manual —</option>
                {featureOptions.map((f) => (
                  <option key={`lbl-${f.name}`} value={f.name}>
                    {f.name} ({f.path})
                  </option>
                ))}
              </select>
            </label>
          </div>
        ) : null}

        <div className="grid gap-4 sm:grid-cols-3">
          <label className="text-sm text-slate-600">
            Latitude path
            <input
              type="text"
              value={config.latitude_path}
              onChange={(e) =>
                setConfig((c) => ({
                  ...c,
                  latitude_path: e.target.value,
                  latitude_feature: null,
                }))
              }
              className="mt-1 block w-full font-mono text-xs border border-slate-200 rounded-lg px-2 py-1.5"
            />
          </label>
          <label className="text-sm text-slate-600">
            Longitude path
            <input
              type="text"
              value={config.longitude_path}
              onChange={(e) =>
                setConfig((c) => ({
                  ...c,
                  longitude_path: e.target.value,
                  longitude_feature: null,
                }))
              }
              className="mt-1 block w-full font-mono text-xs border border-slate-200 rounded-lg px-2 py-1.5"
            />
          </label>
          <label className="text-sm text-slate-600">
            Label path
            <input
              type="text"
              value={config.label_path ?? ""}
              onChange={(e) =>
                setConfig((c) => ({
                  ...c,
                  label_path: e.target.value || null,
                  label_feature: null,
                }))
              }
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

      <GeoAnalyzerMap points={points} mapped={mapped} skipped={skipped} />
    </div>
  );
}
