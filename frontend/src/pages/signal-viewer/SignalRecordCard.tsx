import { Check, Copy, CopyPlus, Pencil, Save, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type SignalRow } from "../../api/client";
import { ensureAdminKey } from "../../lib/adminKey";
import { dispatchInspectorEvent } from "../../signal-viewers/dispatchInspectorEvent";
import { resolveInspectorForRow } from "../../signal-viewers/registry";
import type { InspectorEvent } from "../../signal-viewers/types";

type RecordTab = "inspector" | "raw" | "edit";

interface SignalRecordCardProps {
  entitySlug: string;
  browsedVersion: string;
  row: SignalRow;
  inspectorId: string;
  keyHint?: string | null;
  onRowUpdated: () => void;
  onRowDeleted: () => void;
}

function parsePayloadJson(text: string): Record<string, unknown> | null {
  try {
    const parsed: unknown = JSON.parse(text);
    if (
      parsed === null ||
      typeof parsed !== "object" ||
      Array.isArray(parsed)
    ) {
      return null;
    }
    return parsed as Record<string, unknown>;
  } catch {
    return null;
  }
}

export default function SignalRecordCard({
  entitySlug,
  browsedVersion,
  row,
  inspectorId,
  keyHint,
  onRowUpdated,
  onRowDeleted,
}: SignalRecordCardProps) {
  const navigate = useNavigate();
  const [tab, setTab] = useState<RecordTab>("inspector");
  const [copied, setCopied] = useState(false);
  const [keyCopied, setKeyCopied] = useState(false);
  const [editText, setEditText] = useState("");
  const [editError, setEditError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [showReplicateModal, setShowReplicateModal] = useState(false);
  const [replicateKey, setReplicateKey] = useState("");
  const [replicateText, setReplicateText] = useState("");
  const [replicateError, setReplicateError] = useState<string | null>(null);
  const [replicating, setReplicating] = useState(false);
  const { inspector, mismatched } = resolveInspectorForRow(inspectorId, row);
  const Card = inspector.Card;
  const rawJsonText = useMemo(
    () => JSON.stringify(row.payload, null, 2),
    [row.payload],
  );
  const defaultReplicateKey = `${row.signal_key}-copy`;

  useEffect(() => {
    if (tab !== "edit") {
      setEditText(rawJsonText);
      setEditError(null);
    }
  }, [rawJsonText, tab]);

  const handleEvent = (event: InspectorEvent) => {
    dispatchInspectorEvent(event, { navigate });
  };

  const handleCopyRawJson = useCallback(async () => {
    await navigator.clipboard.writeText(rawJsonText);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }, [rawJsonText]);

  const handleCopyKey = useCallback(async () => {
    await navigator.clipboard.writeText(row.signal_key);
    setKeyCopied(true);
    setTimeout(() => setKeyCopied(false), 1500);
  }, [row.signal_key]);

  const openEdit = () => {
    setEditText(rawJsonText);
    setEditError(null);
    setTab("edit");
  };

  const cancelEdit = () => {
    setEditText(rawJsonText);
    setEditError(null);
    setTab("inspector");
  };

  const saveEdit = async () => {
    const ok = await ensureAdminKey();
    if (!ok) return;

    const payload = parsePayloadJson(editText);
    if (!payload) {
      setEditError(
        editText.trim()
          ? "Payload must be valid JSON object."
          : "Invalid JSON. Fix syntax errors before saving.",
      );
      return;
    }

    setSaving(true);
    setEditError(null);
    try {
      await api.signals.updateRow(
        entitySlug,
        row.signal_key,
        payload,
        browsedVersion,
      );
      setTab("inspector");
      onRowUpdated();
    } catch (e) {
      setEditError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  const openReplicateModal = () => {
    setReplicateKey(defaultReplicateKey);
    setReplicateText(rawJsonText);
    setReplicateError(null);
    setShowReplicateModal(true);
  };

  const closeReplicateModal = () => {
    if (replicating) return;
    setShowReplicateModal(false);
    setReplicateError(null);
  };

  const executeReplicate = async () => {
    const ok = await ensureAdminKey();
    if (!ok) return;

    const key = replicateKey.trim();
    if (!key) {
      setReplicateError("Signal key is required.");
      return;
    }

    const payload = parsePayloadJson(replicateText);
    if (!payload) {
      setReplicateError(
        replicateText.trim()
          ? "Payload must be valid JSON object."
          : "Invalid JSON. Fix syntax errors before saving.",
      );
      return;
    }

    setReplicating(true);
    setReplicateError(null);
    try {
      await api.signals.createRow(entitySlug, key, payload, browsedVersion);
      setShowReplicateModal(false);
      onRowUpdated();
    } catch (e) {
      setReplicateError(e instanceof Error ? e.message : String(e));
    } finally {
      setReplicating(false);
    }
  };

  const closeDeleteConfirm = () => {
    if (deleting) return;
    setShowDeleteConfirm(false);
    setDeleteError(null);
  };

  const executeDelete = async () => {
    const ok = await ensureAdminKey();
    if (!ok) return;

    setDeleting(true);
    setDeleteError(null);
    try {
      await api.signals.deleteRows(
        entitySlug,
        [row.signal_key],
        browsedVersion,
      );
      setShowDeleteConfirm(false);
      onRowDeleted();
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : String(e));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <>
      <article className="rounded-lg border border-slate-200 bg-white overflow-hidden">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-slate-100 bg-slate-50 px-4 py-2 text-xs text-slate-600">
          <span className="flex items-center gap-1 min-w-0">
            <span
              className="font-mono text-slate-800 truncate max-w-md"
              title={row.signal_key}
            >
              {row.signal_key}
            </span>
            <button
              type="button"
              onClick={() => void handleCopyKey()}
              className="shrink-0 rounded p-0.5 text-slate-500 transition-colors hover:bg-slate-200 hover:text-slate-700"
              title="Copy signal key"
              aria-label="Copy signal key"
            >
              {keyCopied ? (
                <Check className="h-3.5 w-3.5 text-emerald-600" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
            </button>
          </span>
          <span>{new Date(row.updated_at).toLocaleString()}</span>
          {row.source_run_id ? (
            <Link
              to={`/runs/${row.source_run_id}`}
              className="font-mono text-concierge-600 hover:underline"
              onClick={(e) => e.stopPropagation()}
            >
              {row.source_run_id}
            </Link>
          ) : (
            <span className="text-slate-400">—</span>
          )}
        </div>

        <div className="border-b border-slate-100 px-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex gap-4">
              <button
                type="button"
                onClick={() => setTab("inspector")}
                className={`border-b-2 -mb-px py-2 text-sm font-medium ${
                  tab === "inspector"
                    ? "border-concierge-600 text-concierge-700"
                    : "border-transparent text-slate-500 hover:text-slate-700"
                }`}
              >
                Inspector
              </button>
              <button
                type="button"
                onClick={() => setTab("raw")}
                className={`border-b-2 -mb-px py-2 text-sm font-medium ${
                  tab === "raw"
                    ? "border-concierge-600 text-concierge-700"
                    : "border-transparent text-slate-500 hover:text-slate-700"
                }`}
              >
                Raw JSON
              </button>
            </div>
            <div className="flex gap-2 py-1">
              <button
                type="button"
                onClick={openEdit}
                className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs font-medium ${
                  tab === "edit"
                    ? "border-concierge-300 bg-concierge-50 text-concierge-800"
                    : "border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <Pencil className="w-3.5 h-3.5" />
                Edit
              </button>
              <button
                type="button"
                onClick={openReplicateModal}
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <CopyPlus className="w-3.5 h-3.5" />
                Replicate
              </button>
              <button
                type="button"
                onClick={() => {
                  setDeleteError(null);
                  setShowDeleteConfirm(true);
                }}
                className="inline-flex items-center gap-1 rounded-md border border-red-200 px-2 py-1 text-xs font-medium text-red-700 hover:bg-red-50"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Delete
              </button>
            </div>
          </div>
        </div>

        <div className="p-4 sm:p-6">
          {tab === "inspector" ? (
            <>
              {mismatched ? (
                <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
                  Inspector mismatch for this row; showing generic JSON view.
                </p>
              ) : null}
              <Card row={row} onEvent={handleEvent} />
            </>
          ) : tab === "raw" ? (
            <div className="overflow-hidden rounded-lg border border-slate-200">
              <div className="flex items-center justify-end border-b border-slate-700 bg-slate-800 px-3 py-1.5">
                <button
                  type="button"
                  onClick={() => void handleCopyRawJson()}
                  className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium text-slate-300 transition-colors hover:bg-slate-700 hover:text-slate-100"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-400" />
                      <span>Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      <span>Copy</span>
                    </>
                  )}
                </button>
              </div>
              <pre className="overflow-x-auto bg-slate-900 p-4 text-xs text-slate-100 max-h-[32rem]">
                {rawJsonText}
              </pre>
            </div>
          ) : (
            <div className="space-y-3">
              <textarea
                value={editText}
                onChange={(e) => setEditText(e.target.value)}
                spellCheck={false}
                className="w-full min-h-[20rem] rounded-lg border border-slate-200 bg-slate-900 p-4 font-mono text-xs text-slate-100 focus:border-concierge-500 focus:outline-none focus:ring-1 focus:ring-concierge-500"
              />
              {editError ? (
                <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
                  {editError}
                </div>
              ) : null}
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={cancelEdit}
                  disabled={saving}
                  className="inline-flex items-center gap-1 px-3 py-2 text-sm text-slate-600 hover:text-slate-900 disabled:opacity-50"
                >
                  <X className="w-4 h-4" />
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={() => void saveEdit()}
                  disabled={saving}
                  className="inline-flex items-center gap-1 rounded-lg bg-concierge-600 px-4 py-2 text-sm font-medium text-white hover:bg-concierge-700 disabled:opacity-50"
                >
                  <Save className="w-4 h-4" />
                  {saving ? "Saving…" : "Save"}
                </button>
              </div>
            </div>
          )}
        </div>
      </article>

      {showReplicateModal ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div
            className="bg-white rounded-lg border border-slate-200 shadow-xl max-w-2xl w-full p-6"
            role="dialog"
            aria-labelledby="replicate-record-title"
          >
            <h2
              id="replicate-record-title"
              className="text-lg font-semibold text-slate-900 mb-2"
            >
              Replicate record
            </h2>
            <p className="text-sm text-slate-600 mb-4">
              Create a new row in version{" "}
              <span className="font-mono text-xs">{browsedVersion}</span> with a
              new signal key and payload copied from this record.
            </p>
            <div className="space-y-4 mb-4">
              <div>
                <label
                  htmlFor={`replicate-key-${row.signal_key}`}
                  className="block text-sm font-medium text-slate-700 mb-1"
                >
                  Signal key
                </label>
                <input
                  id={`replicate-key-${row.signal_key}`}
                  type="text"
                  value={replicateKey}
                  onChange={(e) => setReplicateKey(e.target.value)}
                  spellCheck={false}
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-sm text-slate-900 focus:border-concierge-500 focus:outline-none focus:ring-1 focus:ring-concierge-500"
                />
                {keyHint ? (
                  <p className="mt-1 text-xs text-slate-500">{keyHint}</p>
                ) : null}
              </div>
              <div>
                <label
                  htmlFor={`replicate-payload-${row.signal_key}`}
                  className="block text-sm font-medium text-slate-700 mb-1"
                >
                  Payload JSON
                </label>
                <textarea
                  id={`replicate-payload-${row.signal_key}`}
                  value={replicateText}
                  onChange={(e) => setReplicateText(e.target.value)}
                  spellCheck={false}
                  className="w-full min-h-[16rem] rounded-lg border border-slate-200 bg-slate-900 p-4 font-mono text-xs text-slate-100 focus:border-concierge-500 focus:outline-none focus:ring-1 focus:ring-concierge-500"
                />
              </div>
            </div>
            {replicateError ? (
              <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3 mb-4">
                {replicateError}
              </div>
            ) : null}
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={closeReplicateModal}
                disabled={replicating}
                className="px-4 py-2 text-sm text-slate-600 hover:text-slate-900 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void executeReplicate()}
                disabled={replicating}
                className="px-4 py-2 rounded-lg bg-concierge-600 text-white text-sm font-medium hover:bg-concierge-700 disabled:opacity-50"
              >
                {replicating ? "Creating…" : "Create record"}
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {showDeleteConfirm ? (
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
              This will permanently remove the row from version{" "}
              <span className="font-mono text-xs">{browsedVersion}</span>. This
              cannot be undone.
            </p>
            <p className="font-mono text-xs text-slate-700 break-all rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 mb-4">
              {row.signal_key}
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
