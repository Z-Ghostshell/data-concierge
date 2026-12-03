import { useCallback, useEffect, useState } from "react";
import { api, SignalEntity, SignalEntityVersion } from "../../api/client";
import { ensureAdminKey } from "../../lib/adminKey";

interface SignalVersionsTabProps {
  slug: string;
  entity: SignalEntity;
  onEntityUpdated: (entity: SignalEntity) => void;
}

export default function SignalVersionsTab({
  slug,
  entity,
  onEntityUpdated,
}: SignalVersionsTabProps) {
  const [versions, setVersions] = useState<SignalEntityVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [activeRead, setActiveRead] = useState(entity.active_read_version);
  const [activeWrite, setActiveWrite] = useState(entity.active_write_version);
  const [nextVersion, setNextVersion] = useState(entity.next_version);

  const [replicateSource, setReplicateSource] = useState("");
  const [replicateTarget, setReplicateTarget] = useState("");

  const [annotationEdit, setAnnotationEdit] = useState<{
    version: string;
    text: string;
    hasExisting: boolean;
  } | null>(null);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ent, vers] = await Promise.all([
        api.signals.getEntity(slug),
        api.signals.listVersions(slug),
      ]);
      onEntityUpdated(ent);
      setVersions(vers);
      setActiveRead(ent.active_read_version);
      setActiveWrite(ent.active_write_version);
      setNextVersion(ent.next_version);
      setReplicateSource((prev) => prev || ent.active_read_version);
      setReplicateTarget((prev) => {
        if (prev) return prev;
        const empty = vers.find((v) => v.row_count === 0);
        return empty?.version ?? ent.next_version;
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [slug, onEntityUpdated]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const runAdmin = async (action: () => Promise<void>) => {
    const ok = await ensureAdminKey();
    if (!ok) return;
    setBusy(true);
    setError(null);
    try {
      await action();
      await reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const targetRowCount = (version: string) =>
    versions.find((v) => v.version === version)?.row_count ?? 0;

  const openAnnotationEdit = (v: SignalEntityVersion) => {
    setAnnotationEdit({
      version: v.version,
      text: v.annotation ?? "",
      hasExisting: Boolean(v.annotation),
    });
  };

  const closeAnnotationEdit = () => {
    if (!busy) setAnnotationEdit(null);
  };

  const saveAnnotation = () => {
    if (!annotationEdit) return;
    void runAdmin(async () => {
      await api.signals.setVersionAnnotation(
        slug,
        annotationEdit.version,
        annotationEdit.text.trim() || null,
      );
      setAnnotationEdit(null);
    });
  };

  const deleteAnnotation = () => {
    if (!annotationEdit) return;
    void runAdmin(async () => {
      await api.signals.setVersionAnnotation(
        slug,
        annotationEdit.version,
        null,
      );
      setAnnotationEdit(null);
    });
  };

  if (loading && versions.length === 0) {
    return <p className="text-slate-500 text-sm">Loading versions...</p>;
  }

  return (
    <div className="space-y-6">
      {error ? (
        <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          {error}
        </div>
      ) : null}

      <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-4">
        <h3 className="text-sm font-semibold text-slate-900">
          Active versions
        </h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-sm">
            <span className="text-slate-600">Active read version</span>
            <select
              className="mt-1 block w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
              value={activeRead}
              onChange={(e) => setActiveRead(e.target.value)}
              disabled={busy}
            >
              {versions.map((v) => (
                <option key={v.version} value={v.version}>
                  {v.version}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            <span className="text-slate-600">Active write version</span>
            <select
              className="mt-1 block w-full rounded border border-slate-300 px-2 py-1.5 text-sm"
              value={activeWrite}
              onChange={(e) => setActiveWrite(e.target.value)}
              disabled={busy}
            >
              {versions.map((v) => (
                <option key={v.version} value={v.version}>
                  {v.version}
                </option>
              ))}
            </select>
          </label>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            void runAdmin(async () => {
              const updated = await api.signals.setActiveVersions(slug, {
                active_read_version: activeRead,
                active_write_version: activeWrite,
              });
              onEntityUpdated(updated);
            })
          }
          className="text-sm px-3 py-1.5 rounded bg-concierge-600 text-white hover:bg-concierge-700 disabled:opacity-50"
        >
          Save active versions
        </button>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
        <h3 className="text-sm font-semibold text-slate-900">Next version</h3>
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm">
            <span className="text-slate-600">Tag for next create</span>
            <input
              type="text"
              className="mt-1 block rounded border border-slate-300 px-2 py-1.5 text-sm font-mono"
              value={nextVersion}
              onChange={(e) => setNextVersion(e.target.value)}
              disabled={busy}
            />
          </label>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void runAdmin(async () => {
                const updated = await api.signals.setNextVersion(
                  slug,
                  nextVersion.trim(),
                );
                onEntityUpdated(updated);
              })
            }
            className="text-sm px-3 py-1.5 rounded border border-slate-300 hover:bg-slate-50 disabled:opacity-50"
          >
            Save next version
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void runAdmin(async () => {
                await api.signals.createVersion(slug);
              })
            }
            className="text-sm px-3 py-1.5 rounded bg-slate-800 text-white hover:bg-slate-900 disabled:opacity-50"
          >
            Create version ({entity.next_version})
          </button>
        </div>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
        <h3 className="text-sm font-semibold text-slate-900">Replicate</h3>
        <p className="text-xs text-slate-600">
          Copy source rows into the target. Skips keys that already exist in the
          target. Non-empty targets require confirmation.
        </p>
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm">
            <span className="text-slate-600">Source</span>
            <select
              className="mt-1 block rounded border border-slate-300 px-2 py-1.5 text-sm font-mono"
              value={replicateSource}
              onChange={(e) => setReplicateSource(e.target.value)}
              disabled={busy}
            >
              {versions.map((v) => (
                <option key={v.version} value={v.version}>
                  {v.version} ({v.row_count} rows)
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm">
            <span className="text-slate-600">Target</span>
            <select
              className="mt-1 block rounded border border-slate-300 px-2 py-1.5 text-sm font-mono"
              value={replicateTarget}
              onChange={(e) => setReplicateTarget(e.target.value)}
              disabled={busy}
            >
              {versions.map((v) => (
                <option key={v.version} value={v.version}>
                  {v.version} ({v.row_count} rows)
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            disabled={busy || !replicateSource || !replicateTarget}
            onClick={() => {
              const targetRows = targetRowCount(replicateTarget);
              if (targetRows > 0) {
                const ok = window.confirm(
                  `Replicate from ${replicateSource} into ${replicateTarget}, which already has ${targetRows.toLocaleString()} row(s)? Existing keys in the target will not be overwritten.`,
                );
                if (!ok) return;
              }
              void runAdmin(async () => {
                await api.signals.replicateVersion(slug, {
                  source_version: replicateSource,
                  target_version: replicateTarget,
                  confirm_non_empty_target: targetRows > 0,
                });
              });
            }}
            className="text-sm px-3 py-1.5 rounded border border-slate-300 hover:bg-slate-50 disabled:opacity-50"
          >
            {busy ? "Replicating..." : "Replicate"}
          </button>
        </div>
      </section>

      <section className="rounded-lg border border-slate-200 bg-white overflow-hidden">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50 text-left text-xs text-slate-500 uppercase">
            <tr>
              <th className="px-4 py-2">Version</th>
              <th className="px-4 py-2">Rows</th>
              <th className="px-4 py-2">Created</th>
              <th className="px-4 py-2">Annotation</th>
              <th className="px-4 py-2">Status</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody>
            {versions.map((v) => (
              <tr key={v.version} className="border-t border-slate-100">
                <td className="px-4 py-2 font-mono">{v.version}</td>
                <td className="px-4 py-2">{v.row_count}</td>
                <td className="px-4 py-2 text-slate-600">
                  {new Date(v.created_at).toLocaleString()}
                </td>
                <td className="px-4 py-2 text-slate-600 max-w-xs">
                  {v.annotation ? (
                    <span className="line-clamp-2" title={v.annotation}>
                      {v.annotation}
                    </span>
                  ) : (
                    <span className="text-slate-400">—</span>
                  )}
                </td>
                <td className="px-4 py-2">
                  <div className="flex flex-wrap gap-1">
                    {v.is_active_read ? (
                      <span className="text-xs bg-blue-100 text-blue-800 px-1.5 py-0.5 rounded">
                        read
                      </span>
                    ) : null}
                    {v.is_active_write ? (
                      <span className="text-xs bg-amber-100 text-amber-800 px-1.5 py-0.5 rounded">
                        write
                      </span>
                    ) : null}
                  </div>
                </td>
                <td className="px-4 py-2 text-right space-x-3">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => openAnnotationEdit(v)}
                    className="text-xs text-concierge-600 hover:underline disabled:opacity-40 disabled:no-underline"
                  >
                    {v.annotation ? "Edit" : "Add"}
                  </button>
                  <button
                    type="button"
                    disabled={
                      busy ||
                      v.is_active_read ||
                      v.is_active_write ||
                      versions.length <= 1
                    }
                    onClick={() => {
                      if (
                        !window.confirm(
                          `Delete version ${v.version} and all ${v.row_count} row(s)?`,
                        )
                      ) {
                        return;
                      }
                      void runAdmin(async () => {
                        await api.signals.deleteVersion(slug, v.version);
                      });
                    }}
                    className="text-xs text-red-600 hover:underline disabled:opacity-40 disabled:no-underline"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {annotationEdit ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            className="bg-white rounded-lg border border-slate-200 shadow-xl max-w-lg w-full p-6"
            role="dialog"
            aria-labelledby="version-annotation-title"
          >
            <h3
              id="version-annotation-title"
              className="text-base font-semibold text-slate-900"
            >
              {annotationEdit.hasExisting ? "Edit" : "Add"} annotation for{" "}
              <span className="font-mono">{annotationEdit.version}</span>
            </h3>
            <p className="mt-1 text-sm text-slate-600">
              Free-form note for this version (e.g. purpose, source run, or
              migration notes).
            </p>
            <textarea
              value={annotationEdit.text}
              onChange={(e) =>
                setAnnotationEdit((prev) =>
                  prev ? { ...prev, text: e.target.value } : prev,
                )
              }
              rows={5}
              disabled={busy}
              placeholder="Enter annotation..."
              className="mt-4 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-concierge-500/30 focus:border-concierge-500"
            />
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
              <div>
                {annotationEdit.hasExisting ? (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => deleteAnnotation()}
                    className="text-sm text-red-600 hover:underline disabled:opacity-40 disabled:no-underline"
                  >
                    Delete annotation
                  </button>
                ) : null}
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={closeAnnotationEdit}
                  className="text-sm px-3 py-1.5 rounded border border-slate-300 hover:bg-slate-50 disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => saveAnnotation()}
                  className="text-sm px-3 py-1.5 rounded bg-concierge-600 text-white hover:bg-concierge-700 disabled:opacity-50"
                >
                  Save
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
