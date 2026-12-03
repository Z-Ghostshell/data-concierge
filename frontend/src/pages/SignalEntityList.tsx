import { Radio, Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, SignalEntity } from "../api/client";
import { requireAdminKeyForMutation } from "../lib/adminKey";

export default function SignalEntityList() {
  const [entities, setEntities] = useState<SignalEntity[]>([]);
  const [loading, setLoading] = useState(true);
  const [slug, setSlug] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<SignalEntity | null>(null);
  const [deleteConfirmSlug, setDeleteConfirmSlug] = useState("");
  const [deleting, setDeleting] = useState(false);

  const load = () => {
    api.signals
      .listEntities()
      .then(setEntities)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const createEntity = async () => {
    const s = slug.trim();
    const name = displayName.trim() || s;
    if (!s) return;
    if (!requireAdminKeyForMutation()) return;
    setCreating(true);
    setError(null);
    try {
      await api.signals.createEntity({
        slug: s,
        display_name: name,
        entity_type: "document",
      });
      setSlug("");
      setDisplayName("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setCreating(false);
    }
  };

  const openDelete = (entity: SignalEntity) => {
    setError(null);
    setDeleteConfirmSlug("");
    setDeleteTarget(entity);
  };

  const closeDelete = () => {
    if (deleting) return;
    setDeleteTarget(null);
    setDeleteConfirmSlug("");
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    if (deleteConfirmSlug.trim() !== deleteTarget.slug) return;
    if (!requireAdminKeyForMutation()) return;
    setDeleting(true);
    setError(null);
    try {
      await api.signals.deleteEntity(deleteTarget.slug);
      setDeleteTarget(null);
      setDeleteConfirmSlug("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setDeleting(false);
    }
  };

  const deleteSlugMatches =
    deleteTarget != null && deleteConfirmSlug.trim() === deleteTarget.slug;

  if (loading) {
    return (
      <div className="text-slate-500 py-12 text-center">
        Loading signal entities...
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold text-slate-900 flex items-center gap-2">
          <Radio className="w-6 h-6 text-concierge-600" />
          Signals
        </h1>
        <span className="text-sm text-slate-500">
          {entities.length} entit{entities.length !== 1 ? "ies" : "y"}
        </span>
      </div>

      {error && (
        <div className="mb-4 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          {error}
        </div>
      )}

      <p className="text-sm text-slate-600 mb-6">
        Signal entities are flexible key–JSON tables on the signal-store
        Postgres. Pipelines write via{" "}
        <code className="bg-slate-100 px-1 rounded">sink.signal_upsert</code>.
        Create <code className="bg-slate-100 px-1 rounded">sample_entity</code>{" "}
        before running{" "}
        <code className="bg-slate-100 px-1 rounded">amadeus_sample_ingest</code>.
      </p>

      <div className="bg-white rounded-lg border border-slate-200 p-4 mb-6">
        <h2 className="text-sm font-medium text-slate-700 mb-3">
          Create entity (admin)
        </h2>
        <div className="flex flex-wrap gap-2">
          <input
            type="text"
            placeholder="slug (e.g. sample_entity)"
            value={slug}
            onChange={(e) => setSlug(e.target.value)}
            className="flex-1 min-w-[160px] border border-slate-200 rounded-lg px-3 py-2 text-sm"
          />
          <input
            type="text"
            placeholder="Display name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            className="flex-1 min-w-[160px] border border-slate-200 rounded-lg px-3 py-2 text-sm"
          />
          <button
            type="button"
            onClick={createEntity}
            disabled={creating || !slug.trim()}
            className="flex items-center gap-1 px-4 py-2 rounded-lg bg-concierge-600 text-white text-sm font-medium hover:bg-concierge-700 disabled:opacity-50"
          >
            <Plus className="w-4 h-4" />
            Create
          </button>
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="text-left px-4 py-3 font-medium">Slug</th>
              <th className="text-left px-4 py-3 font-medium">Type</th>
              <th className="text-left px-4 py-3 font-medium">Table</th>
              <th className="text-right px-4 py-3 font-medium">Rows</th>
              <th className="text-right px-4 py-3 font-medium">Actions</th>
            </tr>
          </thead>
          <tbody>
            {entities.length === 0 ? (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center text-slate-500"
                >
                  No signal entities yet.
                </td>
              </tr>
            ) : (
              entities.map((e) => (
                <tr
                  key={e.id}
                  className="border-t border-slate-100 hover:bg-slate-50"
                >
                  <td className="px-4 py-3">
                    <Link
                      to={`/signals/${e.slug}`}
                      className="text-concierge-700 font-medium hover:underline"
                    >
                      {e.slug}
                    </Link>
                    <div className="text-slate-500 text-xs">
                      {e.display_name}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{e.entity_type}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">
                    {e.table_name}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-600 tabular-nums">
                    {e.row_count.toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => openDelete(e)}
                      className="text-slate-400 hover:text-red-600 p-1"
                      title="Remove collection from catalog"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            className="bg-white rounded-lg border border-slate-200 shadow-xl max-w-md w-full p-6"
            role="dialog"
            aria-labelledby="delete-signal-entity-title"
          >
            <h2
              id="delete-signal-entity-title"
              className="text-lg font-semibold text-slate-900 mb-2"
            >
              Delete signal collection?
            </h2>
            <p className="text-sm text-slate-600 mb-4">
              Remove{" "}
              <span className="font-mono font-medium text-slate-900">
                {deleteTarget.slug}
              </span>
              {deleteTarget.display_name &&
              deleteTarget.display_name !== deleteTarget.slug
                ? ` (${deleteTarget.display_name})`
                : ""}{" "}
              from the catalog
              {deleteTarget.row_count > 0
                ? ` (${deleteTarget.row_count.toLocaleString()} rows)`
                : ""}
              . This cannot be undone from the dashboard.
            </p>
            <label className="block text-sm text-slate-700 mb-4">
              Type{" "}
              <span className="font-mono font-medium text-slate-900">
                {deleteTarget.slug}
              </span>{" "}
              to confirm
              <input
                type="text"
                value={deleteConfirmSlug}
                onChange={(e) => setDeleteConfirmSlug(e.target.value)}
                autoFocus
                autoComplete="off"
                spellCheck={false}
                placeholder={deleteTarget.slug}
                className="mt-2 w-full border border-slate-200 rounded-lg px-3 py-2 text-sm font-mono"
                onKeyDown={(e) => {
                  if (e.key === "Enter" && deleteSlugMatches && !deleting) {
                    void confirmDelete();
                  }
                }}
              />
            </label>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={closeDelete}
                disabled={deleting}
                className="px-4 py-2 text-sm text-slate-600 hover:text-slate-900 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void confirmDelete()}
                disabled={deleting || !deleteSlugMatches}
                className="px-4 py-2 rounded-lg bg-red-600 text-white text-sm font-medium hover:bg-red-700 disabled:opacity-50"
              >
                {deleting ? "Deleting..." : "Delete collection"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
