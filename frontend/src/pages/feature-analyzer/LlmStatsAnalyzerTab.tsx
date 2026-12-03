import { Play, Save } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  api,
  FeaturePlan,
  FeatureStackExecuteResult,
  FeatureStackSnapshot,
} from "../../api/client";
import FeatureStatisticsPanel from "../../components/FeatureStatisticsPanel";
import MixedShapeErrorPanel from "../../components/MixedShapeErrorPanel";
import { ensureAdminKey, hasAdminKey } from "../../lib/adminKey";
import {
  parseMixedShapeError,
  type MixedShapeReport,
} from "../../lib/mixedShapeError";

interface LlmStatsAnalyzerTabProps {
  slug: string;
  plan: FeaturePlan | null;
  stack: FeatureStackSnapshot | null;
  dslText: string;
  onDslTextChange: (value: string) => void;
  keyPrefix: string;
  sampleSize: number;
  onPlanUpdated: (plan: FeaturePlan) => void;
}

export default function LlmStatsAnalyzerTab({
  slug,
  plan,
  stack,
  dslText,
  onDslTextChange,
  keyPrefix,
  sampleSize,
  onPlanUpdated,
}: LlmStatsAnalyzerTabProps) {
  const [planPromptSuffix, setPlanPromptSuffix] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mixedShapeReport, setMixedShapeReport] =
    useState<MixedShapeReport | null>(null);
  const [executeResult, setExecuteResult] =
    useState<FeatureStackExecuteResult | null>(null);

  const runExecute = async (regeneratePlan: boolean) => {
    if (!slug) return;
    if (!hasAdminKey()) {
      const ok = await ensureAdminKey();
      if (!ok) return;
    }
    setBusy(true);
    setError(null);
    setMixedShapeReport(null);
    setExecuteResult(null);
    try {
      let dsl: Record<string, unknown> | undefined;
      if (dslText.trim()) {
        dsl = JSON.parse(dslText) as Record<string, unknown>;
      }
      const result = await api.signals.executeFeatureStack(slug, {
        sample_size: sampleSize,
        key_prefix: keyPrefix.trim() || undefined,
        regenerate_plan: regeneratePlan,
        dsl,
        plan_prompt_suffix: planPromptSuffix.trim() || undefined,
      });
      setExecuteResult(result);
      if (result.plan_dsl) {
        onDslTextChange(JSON.stringify(result.plan_dsl, null, 2));
      }
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      const report = parseMixedShapeError(msg);
      setMixedShapeReport(report);
      setError(report ? null : msg);
    } finally {
      setBusy(false);
    }
  };

  const savePlan = async () => {
    if (!slug) return;
    if (!hasAdminKey()) {
      const ok = await ensureAdminKey();
      if (!ok) return;
    }
    setBusy(true);
    setError(null);
    setMixedShapeReport(null);
    try {
      const dsl = JSON.parse(dslText) as Record<string, unknown>;
      const updated = await api.signals.updateFeaturePlan(slug, dsl);
      onPlanUpdated(updated);
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      const report = parseMixedShapeError(msg);
      setMixedShapeReport(report);
      setError(report ? null : msg);
    } finally {
      setBusy(false);
    }
  };

  const stats = executeResult?.statistics ?? stack?.statistics ?? null;
  const displaySampleSize =
    executeResult?.sample_size ?? stack?.sample_size ?? null;
  const snapshotAt = executeResult != null ? null : (stack?.created_at ?? null);

  return (
    <div>
      {mixedShapeReport && (
        <MixedShapeErrorPanel report={mixedShapeReport} className="mb-4" />
      )}
      {error && (
        <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3 mb-4">
          {error}
        </div>
      )}

      <div className="flex flex-wrap gap-2 mb-4">
        <button
          type="button"
          disabled={busy}
          onClick={() => runExecute(false)}
          className="flex items-center gap-1 bg-concierge-600 text-white px-3 py-2 rounded-lg text-sm hover:bg-concierge-700 disabled:opacity-50"
        >
          <Play className="w-4 h-4" />
          Execute (dry-run)
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => runExecute(true)}
          className="text-sm border border-slate-200 px-3 py-2 rounded-lg hover:bg-slate-50 disabled:opacity-50"
        >
          Re-plan + execute
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={savePlan}
          className="flex items-center gap-1 text-sm border border-slate-200 px-3 py-2 rounded-lg hover:bg-slate-50 disabled:opacity-50"
        >
          <Save className="w-4 h-4" />
          Persist plan
        </button>
        {plan && (
          <span className="text-sm text-slate-500 self-center">
            Plan v{plan.version} · {plan.analyzer_type}
          </span>
        )}
        {stack?.run_id && (
          <Link
            to={`/runs/${stack.run_id}`}
            className="text-sm text-concierge-600 hover:underline self-center"
          >
            Last run
          </Link>
        )}
      </div>

      <div className="mb-4">
        <label className="block text-sm font-medium text-slate-700 mb-1">
          LLM instructions (optional)
        </label>
        <textarea
          value={planPromptSuffix}
          onChange={(e) => setPlanPromptSuffix(e.target.value)}
          placeholder="Appended to the schema-analysis prompt on Re-plan + execute (or when no plan exists). Ignored when reusing an existing plan."
          className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm min-h-[72px]"
        />
      </div>

      <div className="mb-8">
        <h2 className="text-sm font-medium text-slate-700 mb-2">
          Feature extraction plan (DSL)
        </h2>
        <textarea
          value={dslText}
          onChange={(e) => onDslTextChange(e.target.value)}
          className="w-full h-80 font-mono text-xs border border-slate-200 rounded-lg p-3"
          placeholder='{"version":1,"features":[...]}'
        />
      </div>

      <FeatureStatisticsPanel
        statistics={stats}
        sampleSize={displaySampleSize}
        snapshotAt={snapshotAt}
      />
    </div>
  );
}
