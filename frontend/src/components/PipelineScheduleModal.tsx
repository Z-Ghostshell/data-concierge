import { CalendarClock, Check, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, Pipeline } from "../api/client";

const CRON_PRESETS: { label: string; value: string }[] = [
  { label: "Hourly", value: "0 * * * *" },
  { label: "Every 6h", value: "0 */6 * * *" },
  { label: "Daily 3am UTC", value: "0 3 * * *" },
  { label: "Weekdays 9am", value: "0 9 * * 1-5" },
];

type Props = {
  open: boolean;
  onClose: () => void;
  onSaved?: (pipelines: Pipeline[]) => void;
};

function cronDraftKey(id: string) {
  return id;
}

export default function PipelineScheduleModal({
  open,
  onClose,
  onSaved,
}: Props) {
  const [pipelines, setPipelines] = useState<Pipeline[]>([]);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.pipelines.list();
      setPipelines(list);
      const next: Record<string, string> = {};
      for (const p of list) {
        next[cronDraftKey(p.id)] = p.schedule_cron ?? "";
      }
      setDrafts(next);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    void load();
  }, [open, load]);

  const setDraft = (id: string, value: string) => {
    setDrafts((prev) => ({ ...prev, [cronDraftKey(id)]: value }));
  };

  const applyPreset = (id: string, cron: string) => {
    setDraft(id, cron);
  };

  const saveRow = async (p: Pipeline) => {
    const raw = drafts[cronDraftKey(p.id)] ?? "";
    const nextCron = raw.trim() === "" ? null : raw.trim();
    const current = p.schedule_cron ?? null;
    if (nextCron === current) return;

    setSavingId(p.id);
    setError(null);
    try {
      const updated = await api.pipelines.update(p.id, {
        schedule_cron: nextCron,
      });
      setPipelines((prev) => {
        const next = prev.map((x) =>
          x.id === p.id
            ? {
                ...x,
                schedule_cron: updated.schedule_cron,
                updated_at: updated.updated_at,
              }
            : x,
        );
        onSaved?.(next);
        return next;
      });
      setDraft(p.id, updated.schedule_cron ?? "");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSavingId(null);
    }
  };

  const clearRow = (id: string) => {
    setDraft(id, "");
  };

  const rowDirty = (p: Pipeline) => {
    const draft = (drafts[cronDraftKey(p.id)] ?? "").trim();
    const saved = p.schedule_cron ?? "";
    return draft !== saved;
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div
        className="bg-white rounded-lg border border-slate-200 shadow-xl w-full max-w-4xl max-h-[90vh] flex flex-col"
        role="dialog"
        aria-labelledby="pipeline-schedule-title"
      >
        <div className="shrink-0 border-b border-slate-200 px-5 py-4 flex items-start justify-between gap-4">
          <div>
            <h2
              id="pipeline-schedule-title"
              className="text-lg font-semibold text-slate-900 flex items-center gap-2"
            >
              <CalendarClock className="w-5 h-5 text-concierge-600" />
              Pipeline schedules
            </h2>
            <p className="text-sm text-slate-500 mt-1">
              Cron expressions trigger runs via the data-concierge scheduler.
              Leave blank for manual runs only. Pipelines must be enabled.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded text-slate-400 hover:text-slate-600 hover:bg-slate-100"
            aria-label="Close"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {error && (
          <div className="mx-5 mt-3 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
            {error}
          </div>
        )}

        <div className="flex-1 overflow-auto px-5 py-4">
          {loading ? (
            <p className="text-sm text-slate-500 text-center py-8">
              Loading pipelines…
            </p>
          ) : pipelines.length === 0 ? (
            <p className="text-sm text-slate-500 text-center py-8">
              No pipelines loaded yet.
            </p>
          ) : (
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-xs font-medium text-slate-500 border-b border-slate-200">
                  <th className="pb-2 pr-3">Pipeline</th>
                  <th className="pb-2 pr-3">Status</th>
                  <th className="pb-2 pr-3 min-w-[14rem]">Cron (UTC)</th>
                  <th className="pb-2 w-28 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {pipelines.map((p) => {
                  const dirty = rowDirty(p);
                  const saving = savingId === p.id;
                  return (
                    <tr
                      key={p.id}
                      className="border-b border-slate-100 align-top"
                    >
                      <td className="py-3 pr-3">
                        <Link
                          to={`/pipelines/${p.id}`}
                          className="font-medium text-concierge-700 hover:text-concierge-800"
                          onClick={onClose}
                        >
                          {p.name}
                        </Link>
                        {p.groups.length > 0 && (
                          <p className="text-xs text-slate-400 mt-0.5 truncate max-w-[12rem]">
                            {p.groups.join(", ")}
                          </p>
                        )}
                      </td>
                      <td className="py-3 pr-3">
                        <span
                          className={`text-xs px-2 py-0.5 rounded-full ${p.enabled ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-500"}`}
                        >
                          {p.enabled ? "Enabled" : "Disabled"}
                        </span>
                      </td>
                      <td className="py-3 pr-3">
                        <input
                          type="text"
                          value={drafts[cronDraftKey(p.id)] ?? ""}
                          onChange={(e) => setDraft(p.id, e.target.value)}
                          placeholder="e.g. 0 */6 * * *"
                          className="w-full font-mono text-xs border border-slate-200 rounded-lg px-2 py-1.5 focus:outline-none focus:ring-2 focus:ring-concierge-500/30 focus:border-concierge-400"
                          spellCheck={false}
                          list="cron-presets"
                        />
                        <div className="flex flex-wrap gap-1 mt-1.5">
                          {CRON_PRESETS.map((preset) => (
                            <button
                              key={preset.value}
                              type="button"
                              onClick={() => applyPreset(p.id, preset.value)}
                              className="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 hover:bg-concierge-50 hover:text-concierge-700"
                            >
                              {preset.label}
                            </button>
                          ))}
                        </div>
                      </td>
                      <td className="py-3 text-right whitespace-nowrap">
                        <div className="flex justify-end gap-1">
                          <button
                            type="button"
                            onClick={() => clearRow(p.id)}
                            className="text-xs px-2 py-1 rounded border border-slate-200 text-slate-600 hover:bg-slate-50"
                            title="Clear schedule (manual only)"
                          >
                            Clear
                          </button>
                          <button
                            type="button"
                            onClick={() => void saveRow(p)}
                            disabled={!dirty || saving}
                            className="text-xs px-2 py-1 rounded bg-concierge-600 text-white hover:bg-concierge-700 disabled:opacity-40 inline-flex items-center gap-1"
                          >
                            <Check className="w-3 h-3" />
                            {saving ? "Saving…" : "Save"}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          <datalist id="cron-presets">
            {CRON_PRESETS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </datalist>
        </div>

        <div className="shrink-0 border-t border-slate-200 px-5 py-3 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-sm text-slate-600 hover:text-slate-900"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
