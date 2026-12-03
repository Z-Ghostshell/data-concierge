import { ChevronLeft } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  api,
  FeatureAnalyzerDefinition,
  FeaturePlan,
  FeatureStackSnapshot,
  SignalEntity,
} from "../api/client";
import SignalEntityModeNav from "../components/SignalEntityModeNav";
import FeatureAnalyzerTabs from "./feature-analyzer/FeatureAnalyzerTabs";
import FeatureAnalyzerToolbar from "./feature-analyzer/FeatureAnalyzerToolbar";
import GeoAnalyzerTab from "./feature-analyzer/GeoAnalyzerTab";
import LlmStatsAnalyzerTab from "./feature-analyzer/LlmStatsAnalyzerTab";
import TimeSeriesAnalyzerTab from "./feature-analyzer/TimeSeriesAnalyzerTab";

const ANALYZER_MAX_RECORDS = {
  llm_stats: 500,
  geo: 500,
  time_series: 5000,
} as const;

export default function FeatureEntityDetail() {
  const { slug = "" } = useParams<{ slug: string }>();
  const [searchParams] = useSearchParams();
  const [entity, setEntity] = useState<SignalEntity | null>(null);
  const [plan, setPlan] = useState<FeaturePlan | null>(null);
  const [stack, setStack] = useState<FeatureStackSnapshot | null>(null);
  const [analyzers, setAnalyzers] = useState<FeatureAnalyzerDefinition[]>([]);
  const [dslText, setDslText] = useState("");
  const [keyPrefix, setKeyPrefix] = useState("");
  const [sampleSize, setSampleSize] = useState(100);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const activeAnalyzer = searchParams.get("analyzer");
  const maxRecords = useMemo(() => {
    if (activeAnalyzer === "time_series")
      return ANALYZER_MAX_RECORDS.time_series;
    if (activeAnalyzer === "geo") return ANALYZER_MAX_RECORDS.geo;
    return ANALYZER_MAX_RECORDS.llm_stats;
  }, [activeAnalyzer]);

  const effectiveSampleSize = Math.min(sampleSize, maxRecords);

  const reload = useCallback(() => {
    if (!slug) return;
    setLoading(true);
    setError(null);
    Promise.all([
      api.signals
        .listEntities()
        .then((list) => list.find((e) => e.slug === slug) ?? null),
      api.signals.getLatestFeaturePlan(slug).catch(() => null),
      api.signals.getLatestFeatureStack(slug).catch(() => null),
      api.signals.listAnalyzers().catch(() => []),
    ])
      .then(([ent, pl, st, az]) => {
        setEntity(ent);
        setPlan(pl);
        setStack(st);
        setAnalyzers(az);
        if (pl) {
          setDslText(JSON.stringify(pl.dsl, null, 2));
        }
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setLoading(false));
  }, [slug]);

  useEffect(() => {
    reload();
  }, [reload]);

  if (loading) {
    return (
      <div className="text-slate-500 py-12 text-center">
        Loading feature store...
      </div>
    );
  }

  if (!entity) {
    return (
      <div>
        <Link
          to="/features"
          className="text-sm text-concierge-600 hover:underline flex items-center gap-1 mb-4"
        >
          <ChevronLeft className="w-4 h-4" />
          Back to Features
        </Link>
        <p className="text-slate-600">Entity not found.</p>
      </div>
    );
  }

  return (
    <div>
      <Link
        to="/features"
        className="text-sm text-concierge-600 hover:underline flex items-center gap-1 mb-4"
      >
        <ChevronLeft className="w-4 h-4" />
        Back to Features
      </Link>

      <div className="mb-2">
        <SignalEntityModeNav slug={slug} mode="features" />
      </div>
      <p className="text-sm text-slate-600 mb-4">{entity.display_name}</p>

      {error ? (
        <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3 mb-4">
          {error}
        </div>
      ) : null}

      <FeatureAnalyzerToolbar
        keyPrefix={keyPrefix}
        onKeyPrefixChange={setKeyPrefix}
        sampleSize={effectiveSampleSize}
        onSampleSizeChange={setSampleSize}
        maxRecords={maxRecords}
      />

      <FeatureAnalyzerTabs analyzers={analyzers}>
        {(tab) => {
          if (tab === "geo") {
            return (
              <GeoAnalyzerTab
                slug={slug}
                plan={plan}
                stack={stack}
                keyPrefix={keyPrefix}
                sampleSize={effectiveSampleSize}
              />
            );
          }
          if (tab === "time_series") {
            return (
              <TimeSeriesAnalyzerTab
                slug={slug}
                plan={plan}
                stack={stack}
                keyPrefix={keyPrefix}
                sampleSize={effectiveSampleSize}
              />
            );
          }
          return (
            <LlmStatsAnalyzerTab
              slug={slug}
              plan={plan}
              stack={stack}
              dslText={dslText}
              onDslTextChange={setDslText}
              keyPrefix={keyPrefix}
              sampleSize={effectiveSampleSize}
              onPlanUpdated={setPlan}
            />
          );
        }}
      </FeatureAnalyzerTabs>
    </div>
  );
}
