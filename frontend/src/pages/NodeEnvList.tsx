import { Layers, Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, NodeEnvSummary } from "../api/client";
import { requireAdminKeyForMutation } from "../lib/adminKey";

export default function NodeEnvList() {
  const [profiles, setProfiles] = useState<NodeEnvSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    api.nodeEnvs
      .list()
      .then(setProfiles)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const createProfile = async () => {
    const name = newName.trim();
    if (!name) return;
    if (!requireAdminKeyForMutation()) return;
    setCreating(true);
    setError(null);
    try {
      await api.nodeEnvs.create({ name });
      setNewName("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setCreating(false);
    }
  };

  const deleteProfile = async (p: NodeEnvSummary) => {
    if (!window.confirm(`Delete profile "${p.name}"?`)) return;
    if (!requireAdminKeyForMutation()) return;
    setError(null);
    try {
      await api.nodeEnvs.delete(p.id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  if (loading) {
    return (
      <div className="text-slate-500 py-12 text-center">
        Loading profiles...
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold text-slate-900 flex items-center gap-2">
          <Layers className="w-6 h-6 text-concierge-600" />
          Node Environments
        </h1>
        <span className="text-sm text-slate-500">
          {profiles.length} profile{profiles.length !== 1 ? "s" : ""}
        </span>
      </div>

      {error && (
        <div className="mb-4 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
          {error}
        </div>
      )}

      <p className="text-sm text-slate-600 mb-6">
        Named integration profiles referenced from pipeline YAML as{" "}
        <code className="bg-slate-100 px-1 rounded">default_node_env</code> or{" "}
        <code className="bg-slate-100 px-1 rounded">node_env</code> on each
        node.
      </p>

      <div className="bg-white rounded-lg border border-slate-200 p-4 mb-6 flex gap-2">
        <input
          type="text"
          placeholder="New profile name (e.g. parallel-prod, prod-parallel)"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          className="flex-1 border border-slate-200 rounded-lg px-3 py-2 text-sm"
        />
        <button
          type="button"
          onClick={createProfile}
          disabled={creating || !newName.trim()}
          className="flex items-center gap-1 px-4 py-2 rounded-lg bg-concierge-600 text-white text-sm font-medium hover:bg-concierge-700 disabled:opacity-50"
        >
          <Plus className="w-4 h-4" />
          Create
        </button>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 divide-y divide-slate-100">
        {profiles.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No profiles yet
          </div>
        ) : (
          profiles.map((p) => (
            <div
              key={p.id}
              className="flex items-center justify-between px-4 py-3 hover:bg-slate-50"
            >
              <Link to={`/node-envs/${p.id}`} className="flex-1 min-w-0">
                <div className="font-medium text-slate-900">{p.name}</div>
                {p.description && (
                  <div className="text-sm text-slate-500 truncate">
                    {p.description}
                  </div>
                )}
                <div className="text-xs text-slate-400 mt-0.5">
                  {p.variable_count} configured variable
                  {p.variable_count !== 1 ? "s" : ""}
                </div>
              </Link>
              <button
                type="button"
                onClick={() => deleteProfile(p)}
                className="p-2 text-slate-400 hover:text-red-600"
                title="Delete profile"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
