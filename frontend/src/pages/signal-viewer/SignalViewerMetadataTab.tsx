import { BarChart3 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  api,
  FeatureStackSnapshot,
  SignalEntity,
  SignalRow,
  SignalViewerDefinition,
} from "../../api/client";
import { ensureAdminKey } from "../../lib/adminKey";

interface SignalViewerMetadataTabProps {
  entity: SignalEntity;
  rows: SignalRow[];
  total: number;
  browsedVersion: string;
  inspectors: SignalViewerDefinition[];
  savedInspectorId: string;
  onRowsDeleted?: () => void;
}

type KeysView = "table" | "bulk_edit";

function MetaField({
  label,
  value,
  mono,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div>
      <dt className="text-xs font-medium text-slate-500">{label}</dt>
      <dd
        className={`mt-0.5 text-sm text-slate-900 ${mono ? "font-mono text-xs break-all" : ""}`}
      >
        {value}
      </dd>
    </div>
  );
}

function parseKeysInput(raw: string): string[] {
  const keys: string[] = [];
  const seen = new Set<string>();
  for (const line of raw.split(/\r?\n/)) {
    const key = line.trim();
    if (!key || seen.has(key)) continue;
    seen.add(key);
    keys.push(key);
  }
  return keys;
}

function mergeKeys(...groups: string[][]): string[] {
  const keys: string[] = [];
  const seen = new Set<string>();
  for (const group of groups) {
    for (const key of group) {
      if (!key || seen.has(key)) continue;
      seen.add(key);
      keys.push(key);
    }
  }
  return keys;
}

export default function SignalViewerMetadataTab({
  entity,
  rows,
  total,
  browsedVersion,
  inspectors,
  savedInspectorId,
  onRowsDeleted,
}: SignalViewerMetadataTabProps) {
  const [latestStack, setLatestStack] = useState<FeatureStackSnapshot | null>(
    null,
  );
  const [keysView, setKeysView] = useState<KeysView>("table");
  const [selectedKeys, setSelectedKeys] = useState<Set<string>>(new Set());
  const [keysInput, setKeysInput] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleteResult, setDeleteResult] = useState<{
    deleted: number;
    notFound: string[];
  } | null>(null);
  const [pendingDeleteKeys, setPendingDeleteKeys] = useState<string[] | null>(
    null,
  );

  const parsedTextKeys = useMemo(() => parseKeysInput(keysInput), [keysInput]);
  const visibleRowKeys = useMemo(
    () => rows.map((row) => row.signal_key),
    [rows],
  );
  const checkedKeys = useMemo(
    () => visibleRowKeys.filter((key) => selectedKeys.has(key)),
    [visibleRowKeys, selectedKeys],
  );
  const allVisibleSelected =
    visibleRowKeys.length > 0 &&
    visibleRowKeys.every((key) => selectedKeys.has(key));
  const someVisibleSelected = visibleRowKeys.some((key) =>
    selectedKeys.has(key),
  );
  const selectAllRef = useRef<HTMLInputElement>(null);
  const keysToDelete = useMemo(
    () => mergeKeys(checkedKeys, parsedTextKeys),
    [checkedKeys, parsedTextKeys],
  );

  useEffect(() => {
    api.signals
      .getLatestFeatureStack(entity.slug)
      .then(setLatestStack)
      .catch(() => setLatestStack(null));
  }, [entity.slug]);

  useEffect(() => {
    if (selectAllRef.current) {
      selectAllRef.current.indeterminate =
        someVisibleSelected && !allVisibleSelected;
    }
  }, [someVisibleSelected, allVisibleSelected]);

  const inspectorLabel =
    inspectors.find((i) => i.id === savedInspectorId)?.label ??
    savedInspectorId;

  const openBulkEdit = () => {
    setKeysView("bulk_edit");
    setSelectedKeys(new Set());
    setKeysInput("");
    setDeleteError(null);
    setDeleteResult(null);
  };

  const closeBulkEdit = () => {
    setKeysView("table");
    setSelectedKeys(new Set());
    setKeysInput("");
    setDeleteError(null);
    setDeleteResult(null);
    setPendingDeleteKeys(null);
  };

  const toggleRowKey = (signalKey: string) => {
    setSelectedKeys((current) => {
      const next = new Set(current);
      if (next.has(signalKey)) {
        next.delete(signalKey);
      } else {
        next.add(signalKey);
      }
      return next;
    });
  };

  const toggleSelectAll = () => {
    setSelectedKeys((current) => {
      const next = new Set(current);
      if (allVisibleSelected) {
        for (const key of visibleRowKeys) next.delete(key);
      } else {
        for (const key of visibleRowKeys) next.add(key);
      }
      return next;
    });
  };

  const openDeleteConfirm = () => {
    if (keysToDelete.length === 0) {
      setDeleteError("Select rows or enter at least one key.");
      return;
    }
    setDeleteError(null);
    setPendingDeleteKeys([...keysToDelete]);
  };

  const closeDeleteConfirm = () => {
    if (deleting) return;
    setPendingDeleteKeys(null);
    setDeleteError(null);
  };

  const executeDelete = async () => {
    if (!pendingDeleteKeys?.length) return;
    const ok = await ensureAdminKey();
    if (!ok) return;

    setDeleting(true);
    setDeleteError(null);
    setDeleteResult(null);
    try {
      const result = await api.signals.deleteRows(
        entity.slug,
        pendingDeleteKeys,
        browsedVersion,
      );
      setDeleteResult({
        deleted: result.deleted,
        notFound: result.not_found,
      });
      if (result.deleted > 0) {
        setSelectedKeys(new Set());
        onRowsDeleted?.();
      }
      setPendingDeleteKeys(null);
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : String(e));
    } finally {
      setDeleting(false);
    }
  };

  const bulkEdit = keysView === "bulk_edit";

  return (
    <div className="space-y-6">
      <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-6">
        <h2 className="text-sm font-semibold text-slate-900 mb-4">Entity</h2>
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <MetaField label="Slug" value={entity.slug} mono />
          <MetaField label="Display name" value={entity.display_name} />
          <MetaField label="Entity type" value={entity.entity_type} />
          <MetaField label="Backend" value={entity.backend_id} />
          <MetaField label="Table" value={entity.table_name} mono />
          <MetaField label="Browsing version" value={browsedVersion} mono />
          <MetaField
            label="Active read / write"
            value={`${entity.active_read_version} / ${entity.active_write_version}`}
            mono
          />
          <MetaField label="Inspector" value={inspectorLabel} />
          <MetaField label="Row count (this version)" value={String(total)} />
          <MetaField
            label="Created"
            value={new Date(entity.created_at).toLocaleString()}
          />
          {entity.key_hint ? (
            <MetaField label="Key hint" value={entity.key_hint} />
          ) : null}
        </dl>
        {latestStack ? (
          <div className="mt-4 pt-4 border-t border-slate-100 text-sm text-slate-600">
            Latest feature stack: plan v{latestStack.plan_version},{" "}
            {latestStack.sample_size} samples,{" "}
            {Object.keys(latestStack.statistics).length} features (
            {new Date(latestStack.created_at).toLocaleString()})
            <Link
              to={`/features/${entity.slug}`}
              className="ml-2 inline-flex items-center gap-1 text-concierge-600 hover:underline"
            >
              <BarChart3 className="w-3.5 h-3.5" />
              Features
            </Link>
          </div>
        ) : null}
      </section>

      <section className="bg-white rounded-lg border border-slate-200 overflow-hidden">
        <div className="border-b border-slate-100 px-4 py-3 flex items-center justify-between gap-2">
          <div className="flex items-baseline gap-2 min-w-0">
            <h2 className="text-sm font-semibold text-slate-900">Keys</h2>
            {!bulkEdit && total > rows.length ? (
              <span className="text-xs text-slate-500">
                Showing {rows.length} of {total} (use Viewer tab to paginate)
              </span>
            ) : null}
          </div>
          {bulkEdit ? (
            <button
              type="button"
              onClick={closeBulkEdit}
              disabled={deleting}
              className="shrink-0 px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 text-slate-600 hover:bg-slate-50 disabled:opacity-50"
            >
              Cancel
            </button>
          ) : (
            <button
              type="button"
              onClick={openBulkEdit}
              className="shrink-0 px-3 py-1.5 text-xs font-medium rounded-md border border-slate-200 text-slate-700 hover:bg-slate-50"
            >
              Bulk edit
            </button>
          )}
        </div>

        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              {bulkEdit ? (
                <th className="text-left px-4 py-3 font-medium w-10">
                  <input
                    ref={selectAllRef}
                    type="checkbox"
                    checked={allVisibleSelected}
                    onChange={toggleSelectAll}
                    disabled={deleting || visibleRowKeys.length === 0}
                    aria-label="Select all"
                    className="rounded border-slate-300 text-red-600 focus:ring-red-500/30"
                  />
                </th>
              ) : null}
              <th className="text-left px-4 py-3 font-medium">Key</th>
              <th className="text-left px-4 py-3 font-medium">Updated</th>
              <th className="text-left px-4 py-3 font-medium">Run</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={bulkEdit ? 4 : 3}
                  className="px-4 py-8 text-center text-slate-500"
                >
                  No rows yet.
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr key={row.signal_key} className="border-t border-slate-100">
                  {bulkEdit ? (
                    <td className="px-4 py-3 align-top">
                      <input
                        type="checkbox"
                        checked={selectedKeys.has(row.signal_key)}
                        onChange={() => toggleRowKey(row.signal_key)}
                        disabled={deleting}
                        aria-label={`Delete ${row.signal_key}`}
                        className="rounded border-slate-300 text-red-600 focus:ring-red-500/30"
                      />
                    </td>
                  ) : null}
                  <td className="px-4 py-3 font-mono text-xs break-all">
                    {row.signal_key}
                  </td>
                  <td className="px-4 py-3 text-slate-600 whitespace-nowrap">
                    {new Date(row.updated_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-slate-500 text-xs font-mono">
                    {row.source_run_id ? (
                      <Link
                        to={`/runs/${row.source_run_id}`}
                        className="text-concierge-600 hover:underline"
                      >
                        {row.source_run_id}
                      </Link>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>

        {bulkEdit ? (
          <div className="border-t border-slate-100 p-4 sm:p-6 space-y-4">
            <div>
              <label
                htmlFor="bulk-edit-keys"
                className="block text-sm font-medium text-slate-900 mb-1"
              >
                Additional keys
              </label>
              <p className="text-sm text-slate-600 mb-2">
                Add keys not shown in the table, one per line. Checked rows and
                pasted keys are combined on delete.
              </p>
              <textarea
                id="bulk-edit-keys"
                value={keysInput}
                onChange={(e) => setKeysInput(e.target.value)}
                rows={6}
                placeholder={
                  entity.key_hint
                    ? `e.g.\nsource:ABC123\nexample_places:token:xyz`
                    : "Paste keys here, one per line"
                }
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm font-mono text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-concierge-500/30 focus:border-concierge-500"
                disabled={deleting}
              />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs text-slate-500">
                {keysToDelete.length === 0
                  ? "No keys selected"
                  : `${keysToDelete.length} key${keysToDelete.length === 1 ? "" : "s"} to delete`}
                {checkedKeys.length > 0 && parsedTextKeys.length > 0
                  ? ` (${checkedKeys.length} checked, ${parsedTextKeys.length} pasted)`
                  : null}
              </span>
              <button
                type="button"
                onClick={openDeleteConfirm}
                disabled={deleting || keysToDelete.length === 0}
                className="px-4 py-2 rounded-lg bg-red-600 text-white text-sm font-medium hover:bg-red-700 disabled:opacity-50"
              >
                Confirm delete
              </button>
            </div>
            {deleteError ? (
              <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
                {deleteError}
              </div>
            ) : null}
            {deleteResult ? (
              <div className="text-sm text-slate-700 bg-slate-50 border border-slate-200 rounded-lg px-4 py-3 space-y-2">
                <p>
                  Deleted{" "}
                  <span className="font-medium">{deleteResult.deleted}</span>{" "}
                  row{deleteResult.deleted === 1 ? "" : "s"}.
                </p>
                {deleteResult.notFound.length > 0 ? (
                  <div>
                    <p className="text-slate-600">
                      {deleteResult.notFound.length} key
                      {deleteResult.notFound.length === 1 ? "" : "s"} not found:
                    </p>
                    <ul className="mt-1 font-mono text-xs text-slate-500 space-y-1">
                      {deleteResult.notFound.map((key) => (
                        <li key={key} className="break-all">
                          {key}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>
        ) : null}
      </section>

      {pendingDeleteKeys ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            className="bg-white rounded-lg border border-slate-200 shadow-xl max-w-lg w-full p-6"
            role="dialog"
            aria-labelledby="confirm-delete-keys-title"
          >
            <h2
              id="confirm-delete-keys-title"
              className="text-lg font-semibold text-slate-900 mb-2"
            >
              Confirm deleting the following records?
            </h2>
            <p className="text-sm text-slate-600 mb-4">
              {pendingDeleteKeys.length} key
              {pendingDeleteKeys.length === 1 ? "" : "s"} will be permanently
              removed from{" "}
              <span className="font-mono text-xs">{entity.table_name}</span>.
              This cannot be undone.
            </p>
            <ul className="max-h-48 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 mb-4 space-y-1">
              {pendingDeleteKeys.map((key) => (
                <li
                  key={key}
                  className="font-mono text-xs text-slate-700 break-all"
                >
                  {key}
                </li>
              ))}
            </ul>
            {deleteError ? (
              <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3 mb-4">
                {deleteError}
              </div>
            ) : null}
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={closeDeleteConfirm}
                disabled={deleting}
                className="px-4 py-2 text-sm text-slate-600 hover:text-slate-900 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={executeDelete}
                disabled={deleting}
                className="px-4 py-2 rounded-lg bg-red-600 text-white text-sm font-medium hover:bg-red-700 disabled:opacity-50"
              >
                {deleting ? "Deleting..." : "Delete records"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
