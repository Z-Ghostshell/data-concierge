import { ChevronLeft, ChevronRight, Save } from "lucide-react";
import type { SignalViewerDefinition } from "../../api/client";

interface SignalViewerToolbarProps {
  keyPrefix: string;
  onKeyPrefixChange: (value: string) => void;
  jsonSearch?: string;
  onJsonSearchChange?: (value: string) => void;
  showJsonSearch?: boolean;
  total: number;
  limit: number;
  offset: number;
  onOffsetChange: (offset: number) => void;
  inspectors: SignalViewerDefinition[];
  selectedInspectorId: string;
  onInspectorChange: (id: string) => void;
  onSaveInspector: () => void;
  savingInspector: boolean;
  inspectorDirty: boolean;
}

export default function SignalViewerToolbar({
  keyPrefix,
  onKeyPrefixChange,
  jsonSearch = "",
  onJsonSearchChange,
  showJsonSearch = false,
  total,
  limit,
  offset,
  onOffsetChange,
  inspectors,
  selectedInspectorId,
  onInspectorChange,
  onSaveInspector,
  savingInspector,
  inspectorDirty,
}: SignalViewerToolbarProps) {
  const page = Math.floor(offset / limit) + 1;
  const totalPages = Math.max(1, Math.ceil(total / limit));
  const canPrev = offset > 0;
  const canNext = offset + limit < total;

  return (
    <div className="mb-6 space-y-3">
      <div className="flex flex-wrap gap-2 items-center">
        <input
          type="text"
          placeholder="Filter keys by prefix"
          value={keyPrefix}
          onChange={(e) => onKeyPrefixChange(e.target.value)}
          className="border border-slate-200 rounded-lg px-3 py-2 text-sm w-64"
        />
        {showJsonSearch && onJsonSearchChange ? (
          <input
            type="text"
            placeholder="Search JSON (exact keyword)"
            value={jsonSearch}
            onChange={(e) => onJsonSearchChange(e.target.value)}
            className="border border-slate-200 rounded-lg px-3 py-2 text-sm w-72"
          />
        ) : null}
        <span className="text-sm text-slate-500">
          {total} row{total !== 1 ? "s" : ""}
        </span>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          Inspector
          <select
            value={selectedInspectorId}
            onChange={(e) => onInspectorChange(e.target.value)}
            className="border border-slate-200 rounded-lg px-2 py-1.5 text-sm min-w-[12rem]"
          >
            {inspectors.map((i) => (
              <option key={i.id} value={i.id}>
                {i.label}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          disabled={!inspectorDirty || savingInspector}
          onClick={onSaveInspector}
          className="flex items-center gap-1 bg-concierge-600 text-white px-3 py-2 rounded-lg text-sm hover:bg-concierge-700 disabled:opacity-50"
        >
          <Save className="w-4 h-4" />
          {savingInspector ? "Saving…" : "Save inspector"}
        </button>
      </div>

      {total > limit ? (
        <div className="flex items-center gap-2 text-sm text-slate-600">
          <button
            type="button"
            disabled={!canPrev}
            onClick={() => onOffsetChange(Math.max(0, offset - limit))}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 hover:bg-slate-50 disabled:opacity-40"
          >
            <ChevronLeft className="w-4 h-4" />
            Prev
          </button>
          <span>
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            disabled={!canNext}
            onClick={() => onOffsetChange(offset + limit)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 hover:bg-slate-50 disabled:opacity-40"
          >
            Next
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      ) : null}
    </div>
  );
}
