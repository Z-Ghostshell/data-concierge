import { Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, SignalEntity, SignalRow } from "../../api/client";
import { ensureAdminKey } from "../../lib/adminKey";

interface SignalSingleListTableProps {
  entity: SignalEntity;
  rows: SignalRow[];
  browsedVersion: string;
  onRowDeleted: () => void;
}

export default function SignalSingleListTable({
  entity,
  rows,
  browsedVersion,
  onRowDeleted,
}: SignalSingleListTableProps) {
  const [pendingDeleteKey, setPendingDeleteKey] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const openDeleteConfirm = (signalKey: string) => {
    setDeleteError(null);
    setPendingDeleteKey(signalKey);
  };

  const closeDeleteConfirm = () => {
    if (deleting) return;
    setPendingDeleteKey(null);
    setDeleteError(null);
  };

  const executeDelete = async () => {
    if (!pendingDeleteKey) return;
    const ok = await ensureAdminKey();
    if (!ok) return;

    setDeleting(true);
    setDeleteError(null);
    try {
      await api.signals.deleteRows(
        entity.slug,
        [pendingDeleteKey],
        browsedVersion,
      );
      setPendingDeleteKey(null);
      onRowDeleted();
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : String(e));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <>
      <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="text-left px-4 py-3 font-medium">Key</th>
              <th className="text-left px-4 py-3 font-medium">Updated</th>
              <th className="text-left px-4 py-3 font-medium">Run</th>
              <th className="text-right px-4 py-3 font-medium w-24">Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={4}
                  className="px-4 py-8 text-center text-slate-500"
                >
                  No matching rows.
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr key={row.signal_key} className="border-t border-slate-100">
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
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => openDeleteConfirm(row.signal_key)}
                      className="inline-flex items-center gap-1 rounded-md border border-red-200 px-2 py-1 text-xs font-medium text-red-700 hover:bg-red-50"
                      aria-label={`Delete ${row.signal_key}`}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      Delete
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {pendingDeleteKey ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            className="bg-white rounded-lg border border-slate-200 shadow-xl max-w-lg w-full p-6"
            role="dialog"
            aria-labelledby="confirm-delete-record-title"
          >
            <h2
              id="confirm-delete-record-title"
              className="text-lg font-semibold text-slate-900 mb-2"
            >
              Delete this record?
            </h2>
            <p className="text-sm text-slate-600 mb-4">
              This will permanently remove the row from{" "}
              <span className="font-mono text-xs">{entity.table_name}</span>.
              This cannot be undone.
            </p>
            <p className="font-mono text-xs text-slate-700 break-all rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 mb-4">
              {pendingDeleteKey}
            </p>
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
                onClick={() => void executeDelete()}
                disabled={deleting}
                className="px-4 py-2 rounded-lg bg-red-600 text-white text-sm font-medium hover:bg-red-700 disabled:opacity-50"
              >
                {deleting ? "Deleting..." : "Delete record"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}
