import { Plus, X } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";

type Props = {
  pipelineId: string;
  groups: string[];
  allGroups: string[];
  onChange: (groups: string[]) => void;
};

export default function PipelineGroupEditor({
  pipelineId,
  groups,
  allGroups,
  onChange,
}: Props) {
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);

  const save = async (next: string[]) => {
    setSaving(true);
    try {
      const updated = await api.pipelines.update(pipelineId, { groups: next });
      onChange(updated.groups);
    } finally {
      setSaving(false);
    }
  };

  const addGroup = async () => {
    const name = draft.trim();
    if (!name || groups.includes(name)) {
      setDraft("");
      return;
    }
    await save([...groups, name]);
    setDraft("");
  };

  const removeGroup = async (name: string) => {
    await save(groups.filter((g) => g !== name));
  };

  const suggestions = allGroups.filter((g) => !groups.includes(g));

  return (
    <div className="mt-3">
      <p className="text-xs font-medium text-slate-700 mb-1.5">Groups</p>
      <div className="flex flex-wrap items-center gap-1.5 mb-2">
        {groups.length === 0 && (
          <span className="text-xs text-slate-400">No groups assigned</span>
        )}
        {groups.map((g) => (
          <span
            key={g}
            className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700"
          >
            {g}
            <button
              type="button"
              disabled={saving}
              onClick={() => removeGroup(g)}
              className="text-slate-400 hover:text-slate-700 disabled:opacity-50"
              aria-label={`Remove group ${g}`}
            >
              <X className="w-3 h-3" />
            </button>
          </span>
        ))}
      </div>
      <div className="flex gap-2 max-w-md">
        <input
          type="text"
          list="pipeline-group-suggestions"
          value={draft}
          disabled={saving}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              void addGroup();
            }
          }}
          placeholder="Add or create group…"
          className="flex-1 border border-slate-200 rounded-lg px-3 py-1.5 text-sm"
        />
        <datalist id="pipeline-group-suggestions">
          {suggestions.map((g) => (
            <option key={g} value={g} />
          ))}
        </datalist>
        <button
          type="button"
          disabled={saving || !draft.trim()}
          onClick={() => void addGroup()}
          className="inline-flex items-center gap-1 text-xs px-3 py-1.5 rounded border border-slate-200 hover:bg-slate-50 text-slate-600 disabled:opacity-50"
        >
          <Plus className="w-3.5 h-3.5" />
          Add
        </button>
      </div>
    </div>
  );
}
