import {
  CalendarClock,
  Clock,
  Filter,
  GitBranch,
  MoreHorizontal,
  Power,
  PowerOff,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, PIPELINE_GROUP_UNGROUPED, Pipeline } from "../api/client";
import PipelineLoadModal from "../components/PipelineLoadModal";
import PipelineScheduleModal from "../components/PipelineScheduleModal";
import {
  buildListSearchParams,
  ENABLED_FILTER_DEFAULT,
  filtersFromSearchParams,
  hasFilterSearchParams,
  loadPipelineListFilters,
  pipelineListHref,
  savePipelineListFilters,
  type EnabledFilter,
} from "../lib/pipelineListFilters";

export default function PipelineList() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { group: groupFilter, enabled: enabledFilter } =
    filtersFromSearchParams(searchParams);

  const [pipelines, setPipelines] = useState<Pipeline[]>([]);
  const [allGroups, setAllGroups] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [menuOpenId, setMenuOpenId] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Pipeline | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [loadOpen, setLoadOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reloadPipelines = () => {
    const groupParam =
      groupFilter != null && groupFilter !== "" ? groupFilter : undefined;
    const enabledParam =
      enabledFilter === "enabled"
        ? true
        : enabledFilter === "disabled"
          ? false
          : undefined;
    setLoading(true);
    Promise.all([
      api.pipelines.list(groupParam, enabledParam),
      api.pipelines.listGroups(),
    ])
      .then(([list, groups]) => {
        setPipelines(list);
        setAllGroups(groups);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (!hasFilterSearchParams(searchParams)) {
      const stored = loadPipelineListFilters();
      if (stored) {
        const qs = new URLSearchParams(
          buildListSearchParams(stored.group, stored.enabled),
        ).toString();
        if (qs) {
          setSearchParams(qs, { replace: true });
          return;
        }
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- restore once on mount
  }, []);

  useEffect(() => {
    savePipelineListFilters({
      group: groupFilter,
      enabled: enabledFilter,
    });
  }, [groupFilter, enabledFilter]);

  useEffect(() => {
    setLoading(true);
    const groupParam =
      groupFilter != null && groupFilter !== "" ? groupFilter : undefined;
    const enabledParam =
      enabledFilter === "enabled"
        ? true
        : enabledFilter === "disabled"
          ? false
          : undefined;
    Promise.all([
      api.pipelines.list(groupParam, enabledParam),
      api.pipelines.listGroups(),
    ])
      .then(([list, groups]) => {
        setPipelines(list);
        setAllGroups(groups);
      })
      .finally(() => setLoading(false));
  }, [groupFilter, enabledFilter]);

  useEffect(() => {
    if (menuOpenId == null) return;
    const onPointerDown = (e: MouseEvent) => {
      if ((e.target as Element).closest("[data-pipeline-menu]")) return;
      setMenuOpenId(null);
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [menuOpenId]);

  const setGroupFilter = (value: string | null) => {
    const group = value == null || value === "" ? null : value;
    setSearchParams(buildListSearchParams(group, enabledFilter));
  };

  const setEnabledFilter = (value: EnabledFilter) => {
    setSearchParams(
      buildListSearchParams(
        groupFilter != null && groupFilter !== "" ? groupFilter : null,
        value,
      ),
    );
  };

  const toggleEnabled = async (p: Pipeline) => {
    const updated = await api.pipelines.update(p.id, { enabled: !p.enabled });
    setPipelines((prev) => {
      const next = prev.map((x) =>
        x.id === p.id ? { ...x, enabled: updated.enabled } : x,
      );
      if (enabledFilter === "enabled" && !updated.enabled) {
        return next.filter((x) => x.id !== p.id);
      }
      if (enabledFilter === "disabled" && updated.enabled) {
        return next.filter((x) => x.id !== p.id);
      }
      return next;
    });
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    setError(null);
    try {
      await api.pipelines.delete(deleteTarget.id);
      setPipelines((prev) => prev.filter((x) => x.id !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="text-slate-500 py-12 text-center">
        Loading pipelines...
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6 gap-4 flex-wrap">
        <h1 className="text-2xl font-semibold text-slate-900">Pipelines</h1>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <Filter className="w-4 h-4 text-slate-400" />
            <span className="sr-only">Filter by group</span>
            <select
              value={groupFilter ?? ""}
              onChange={(e) => {
                const v = e.target.value;
                setGroupFilter(v === "" ? null : v);
              }}
              className="border border-slate-200 rounded-lg px-2 py-1.5 text-sm bg-white"
            >
              <option value="">All groups</option>
              <option value={PIPELINE_GROUP_UNGROUPED}>Ungrouped</option>
              {allGroups.map((g) => (
                <option key={g} value={g}>
                  {g}
                </option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <span className="sr-only">Filter by status</span>
            <select
              value={enabledFilter}
              onChange={(e) =>
                setEnabledFilter(e.target.value as EnabledFilter)
              }
              className="border border-slate-200 rounded-lg px-2 py-1.5 text-sm bg-white"
            >
              <option value="enabled">Enabled</option>
              <option value="disabled">Disabled</option>
              <option value="all">All</option>
            </select>
          </label>
          <span className="text-sm text-slate-500">
            {pipelines.length} pipeline{pipelines.length !== 1 ? "s" : ""}
          </span>
          <button
            type="button"
            onClick={() => setLoadOpen(true)}
            className="text-sm px-3 py-1.5 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1.5"
          >
            <Upload className="w-4 h-4 text-concierge-600" />
            Load
          </button>
          <button
            type="button"
            onClick={() => setScheduleOpen(true)}
            className="text-sm px-3 py-1.5 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1.5"
          >
            <CalendarClock className="w-4 h-4 text-concierge-600" />
            Schedule
          </button>
        </div>
      </div>

      {error && (
        <div className="mb-4 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          {error}
        </div>
      )}

      {pipelines.length === 0 ? (
        <div className="bg-white rounded-lg border border-slate-200 p-12 text-center text-slate-500">
          {groupFilter || enabledFilter !== ENABLED_FILTER_DEFAULT ? (
            <>No pipelines match the current filters.</>
          ) : (
            <>
              No pipelines yet. Use{" "}
              <button
                type="button"
                onClick={() => setLoadOpen(true)}
                className="text-concierge-700 hover:underline font-medium"
              >
                Load
              </button>{" "}
              to import a YAML file or folder.
            </>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {pipelines.map((p) => (
            <div
              key={p.id}
              role="link"
              tabIndex={0}
              onClick={() => navigate(`/pipelines/${p.id}`)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  navigate(`/pipelines/${p.id}`);
                }
              }}
              className="bg-white rounded-lg border border-slate-200 p-4 hover:border-concierge-300 transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3 flex-wrap">
                <span className="text-lg font-medium text-concierge-700">
                  {p.name}
                </span>
                {p.groups.map((g) => (
                  <button
                    key={g}
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      navigate(pipelineListHref({ group: g }));
                    }}
                    className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 hover:bg-concierge-50 hover:text-concierge-700"
                  >
                    {g}
                  </button>
                ))}
                <span
                  className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full ${p.enabled ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-500"}`}
                >
                  {p.enabled ? (
                    <Power className="w-3 h-3" />
                  ) : (
                    <PowerOff className="w-3 h-3" />
                  )}
                  {p.enabled ? "Enabled" : "Disabled"}
                </span>
              </div>
              <div className="mt-2 flex items-end justify-between gap-3">
                <div className="flex items-center gap-4 text-sm text-slate-500 flex-wrap min-w-0">
                  {p.description && <span>{p.description}</span>}
                  <span className="flex items-center gap-1">
                    <GitBranch className="w-3.5 h-3.5" />
                    {p.node_count} nodes, {p.edge_count} edges
                  </span>
                  {p.schedule_cron && (
                    <span className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5" />
                      {p.schedule_cron}
                    </span>
                  )}
                </div>
                <div
                  className="relative shrink-0"
                  data-pipeline-menu
                  onClick={(e) => e.stopPropagation()}
                  onKeyDown={(e) => e.stopPropagation()}
                >
                  <button
                    type="button"
                    onClick={() =>
                      setMenuOpenId((id) => (id === p.id ? null : p.id))
                    }
                    className="p-1.5 rounded text-slate-400 hover:text-slate-600 hover:bg-slate-100"
                    aria-label="Pipeline actions"
                    aria-expanded={menuOpenId === p.id}
                  >
                    <MoreHorizontal className="w-4 h-4" />
                  </button>
                  {menuOpenId === p.id && (
                    <div className="absolute bottom-full right-0 mb-1 w-36 rounded-lg border border-slate-200 bg-white shadow-lg py-1 z-10">
                      <button
                        type="button"
                        onClick={() => {
                          setMenuOpenId(null);
                          void toggleEnabled(p);
                        }}
                        className="w-full flex items-center gap-2 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"
                      >
                        {p.enabled ? (
                          <PowerOff className="w-3.5 h-3.5" />
                        ) : (
                          <Power className="w-3.5 h-3.5" />
                        )}
                        {p.enabled ? "Disable" : "Enable"}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setMenuOpenId(null);
                          setDeleteTarget(p);
                        }}
                        className="w-full flex items-center gap-2 px-3 py-2 text-sm text-red-600 hover:bg-red-50"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        Delete
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <PipelineLoadModal
        open={loadOpen}
        onClose={() => setLoadOpen(false)}
        onLoaded={reloadPipelines}
      />

      <PipelineScheduleModal
        open={scheduleOpen}
        onClose={() => setScheduleOpen(false)}
        onSaved={(updated) => {
          setPipelines((prev) => {
            const byId = new Map(updated.map((p) => [p.id, p]));
            return prev.map((p) => {
              const u = byId.get(p.id);
              return u ? { ...p, schedule_cron: u.schedule_cron } : p;
            });
          });
        }}
      />

      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            className="bg-white rounded-lg border border-slate-200 shadow-xl max-w-md w-full p-6"
            role="dialog"
            aria-labelledby="delete-pipeline-title"
          >
            <h2
              id="delete-pipeline-title"
              className="text-lg font-semibold text-slate-900 mb-2"
            >
              Delete pipeline?
            </h2>
            <p className="text-sm text-slate-600 mb-6">
              <span className="font-medium text-slate-900">
                {deleteTarget.name}
              </span>{" "}
              and its run history will be permanently removed. This cannot be
              undone.
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                disabled={deleting}
                className="px-4 py-2 text-sm text-slate-600 hover:text-slate-900 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={confirmDelete}
                disabled={deleting}
                className="px-4 py-2 rounded-lg bg-red-600 text-white text-sm font-medium hover:bg-red-700 disabled:opacity-50"
              >
                {deleting ? "Deleting..." : "Delete pipeline"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
