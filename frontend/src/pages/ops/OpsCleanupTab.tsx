import { useCallback, useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import {
  api,
  ensureAdminKey,
  type ArtifactPurgeReport,
  type ArtifactSummary,
  type ArtifactTier,
} from "../../api/client";
import { useAdminKeyReady } from "../../hooks/useAdminKeyReady";

const TIER_OPTIONS: { id: ArtifactTier; label: string }[] = [
  { id: "signal", label: "Signal pipelines (success)" },
  { id: "failed", label: "Failed / cancelled runs" },
  { id: "bronze_only", label: "Bronze-only pipelines" },
  { id: "orphan", label: "Orphan bronze files" },
];

function formatBytes(bytes: number | null | undefined): string {
  if (bytes == null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KiB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MiB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GiB`;
}

export default function OpsCleanupTab() {
  const adminReady = useAdminKeyReady();
  const [summary, setSummary] = useState<ArtifactSummary | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [loadingSummary, setLoadingSummary] = useState(false);

  const [tiers, setTiers] = useState<Set<ArtifactTier>>(
    () => new Set(["signal", "failed"]),
  );
  const [signalDays, setSignalDays] = useState(7);
  const [failedDays, setFailedDays] = useState(14);
  const [bronzeOnlyDays, setBronzeOnlyDays] = useState(30);
  const [orphanDays, setOrphanDays] = useState(30);
  const [limit, setLimit] = useState(50);

  const [preview, setPreview] = useState<ArtifactPurgeReport | null>(null);
  const [result, setResult] = useState<ArtifactPurgeReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    if (!adminReady) return;
    setLoadingSummary(true);
    setSummaryError(null);
    try {
      const data = await api.ops.artifacts.summary();
      setSummary(data);
      const d = data.defaults;
      if (typeof d.signal_retention_days === "number") {
        setSignalDays(d.signal_retention_days);
      }
      if (typeof d.failed_retention_days === "number") {
        setFailedDays(d.failed_retention_days);
      }
      if (typeof d.bronze_only_retention_days === "number") {
        setBronzeOnlyDays(d.bronze_only_retention_days);
      }
      if (typeof d.orphan_days === "number") {
        setOrphanDays(d.orphan_days);
      }
    } catch (e) {
      setSummaryError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoadingSummary(false);
    }
  }, [adminReady]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  function toggleTier(id: ArtifactTier) {
    setTiers((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function buildBody() {
    return {
      tiers: Array.from(tiers),
      signal_retention_days: signalDays,
      failed_retention_days: failedDays,
      bronze_only_retention_days: bronzeOnlyDays,
      orphan_days: orphanDays,
      limit,
    };
  }

  async function runPreview() {
    if (!(await ensureAdminKey())) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const report = await api.ops.artifacts.preview(buildBody());
      setPreview(report);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function runPurge() {
    if (!(await ensureAdminKey())) return;
    const eligible = preview?.runs_eligible ?? 0;
    const bytes = preview?.bytes_freed ?? 0;
    const ok = window.confirm(
      `Delete up to ${eligible} run artifact set(s) (~${formatBytes(bytes)})?\n\nSignal DB data is not affected.`,
    );
    if (!ok) return;

    setBusy(true);
    setError(null);
    try {
      const report = await api.ops.artifacts.purge(buildBody());
      setResult(report);
      setPreview(null);
      await loadSummary();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  const report = result ?? preview;

  return (
    <div className="space-y-6">
      <p className="text-sm text-slate-600">
        Remove pipeline artifact files (bronze dumps and materialized run
        outputs) after data has been persisted to the signal store. Automatic
        cleanup runs on the scheduler when enabled.
      </p>

      {!adminReady ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Set an admin API key (top right) to view volume usage and run cleanup.
        </div>
      ) : null}

      <section className="rounded-lg border border-slate-200 bg-white p-4">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">
          Volume summary
        </h2>
        {loadingSummary ? (
          <p className="text-sm text-slate-500">Loading…</p>
        ) : summaryError ? (
          <p className="text-sm text-red-600">{summaryError}</p>
        ) : summary ? (
          <div className="space-y-3 text-sm">
            <p className="text-slate-600">
              Root:{" "}
              <code className="text-xs bg-slate-100 px-1 rounded">
                {summary.artifact_root}
              </code>{" "}
              ({summary.storage})
            </p>
            <p>
              Used {formatBytes(summary.used_bytes)} /{" "}
              {formatBytes(summary.total_bytes)} (
              {formatBytes(summary.free_bytes)} free)
            </p>
            {summary.top_level.length > 0 ? (
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-slate-500">
                    <th className="py-1 font-medium">Path</th>
                    <th className="py-1 font-medium text-right">Size</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.top_level.map((row) => (
                    <tr key={row.name} className="border-b border-slate-50">
                      <td className="py-1 font-mono text-xs">{row.name}/</td>
                      <td className="py-1 text-right tabular-nums">
                        {formatBytes(row.bytes)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-slate-500">No artifact directories yet.</p>
            )}
          </div>
        ) : null}
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900">Purge options</h2>

        <div className="flex flex-wrap gap-4">
          {TIER_OPTIONS.map(({ id, label }) => (
            <label key={id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={tiers.has(id)}
                onChange={() => toggleTier(id)}
              />
              {label}
            </label>
          ))}
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
          <label className="flex flex-col gap-1">
            Signal retention (days)
            <input
              type="number"
              min={0}
              className="border border-slate-200 rounded px-2 py-1"
              value={signalDays}
              onChange={(e) => setSignalDays(Number(e.target.value))}
            />
          </label>
          <label className="flex flex-col gap-1">
            Failed retention (days)
            <input
              type="number"
              min={0}
              className="border border-slate-200 rounded px-2 py-1"
              value={failedDays}
              onChange={(e) => setFailedDays(Number(e.target.value))}
            />
          </label>
          <label className="flex flex-col gap-1">
            Bronze-only retention (days)
            <input
              type="number"
              min={0}
              className="border border-slate-200 rounded px-2 py-1"
              value={bronzeOnlyDays}
              onChange={(e) => setBronzeOnlyDays(Number(e.target.value))}
            />
          </label>
          <label className="flex flex-col gap-1">
            Orphan retention (days)
            <input
              type="number"
              min={0}
              className="border border-slate-200 rounded px-2 py-1"
              value={orphanDays}
              onChange={(e) => setOrphanDays(Number(e.target.value))}
            />
          </label>
        </div>

        <label className="flex flex-col gap-1 text-sm max-w-xs">
          Max runs per request
          <input
            type="number"
            min={1}
            max={500}
            className="border border-slate-200 rounded px-2 py-1"
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
          />
        </label>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busy || tiers.size === 0}
            onClick={() => void runPreview()}
            className="px-3 py-1.5 text-sm rounded bg-slate-100 hover:bg-slate-200 disabled:opacity-50"
          >
            Preview
          </button>
          <button
            type="button"
            disabled={busy || !preview || preview.runs_eligible === 0}
            onClick={() => void runPurge()}
            className="inline-flex items-center gap-1 px-3 py-1.5 text-sm rounded bg-red-600 text-white hover:bg-red-700 disabled:opacity-50"
          >
            <Trash2 className="w-4 h-4" />
            Run cleanup
          </button>
        </div>

        {error ? <p className="text-sm text-red-600">{error}</p> : null}
      </section>

      {report ? (
        <section className="rounded-lg border border-slate-200 bg-white p-4">
          <h2 className="text-sm font-semibold text-slate-900 mb-2">
            {result ? "Cleanup result" : "Preview"}
          </h2>
          <p className="text-sm text-slate-600 mb-3">
            Eligible: {report.runs_eligible} · Deleted: {report.runs_deleted} ·
            Orphans: {report.orphans_deleted} · Freed:{" "}
            {formatBytes(report.bytes_freed)}
          </p>
          {report.errors.length > 0 ? (
            <ul className="text-sm text-red-600 mb-3 list-disc pl-5">
              {report.errors.map((err) => (
                <li key={err}>{err}</li>
              ))}
            </ul>
          ) : null}
          {report.items.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-slate-500">
                    <th className="py-1 pr-2 font-medium">Pipeline</th>
                    <th className="py-1 pr-2 font-medium">Run</th>
                    <th className="py-1 pr-2 font-medium">Tier</th>
                    <th className="py-1 pr-2 font-medium">Action</th>
                    <th className="py-1 pr-2 font-medium text-right">Size</th>
                  </tr>
                </thead>
                <tbody>
                  {report.items.map((item, idx) => (
                    <tr
                      key={`${item.run_id}-${idx}`}
                      className="border-b border-slate-50"
                    >
                      <td className="py-1 pr-2">{item.pipeline_name ?? "—"}</td>
                      <td className="py-1 pr-2 font-mono text-xs">
                        {item.run_id ? item.run_id.slice(0, 8) : "orphan"}
                      </td>
                      <td className="py-1 pr-2">{item.tier ?? "—"}</td>
                      <td className="py-1 pr-2">
                        {item.action}
                        {item.skipped_reason ? (
                          <span className="text-slate-500">
                            {" "}
                            ({item.skipped_reason})
                          </span>
                        ) : null}
                      </td>
                      <td className="py-1 text-right tabular-nums">
                        {formatBytes(item.bytes)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-slate-500">No eligible artifacts.</p>
          )}
        </section>
      ) : null}
    </div>
  );
}
