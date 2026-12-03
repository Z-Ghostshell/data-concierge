import { AlertTriangle, ExternalLink } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, RunEnvironmentResponse } from "../api/client";
import NodeStatusBadge from "./NodeStatusBadge";

const KEY_LABELS: Record<string, string> = {
  LLM_ROUTER_BASE_URL: "Router base URL",
  LLM_ROUTER_API_KEY: "Router API key",
  OPENAI_BASE_URL: "OpenAI base URL (legacy alias)",
  OPENAI_API_KEY: "OpenAI API key (legacy alias)",
};

function labelForKey(key: string): string {
  return KEY_LABELS[key] ?? key;
}

export default function RunEnvironmentPanel({ runId }: { runId: string }) {
  const [env, setEnv] = useState<RunEnvironmentResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.runs
      .getEnvironment(runId)
      .then(setEnv)
      .catch((e) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setLoading(false));
  }, [runId]);

  if (loading) {
    return (
      <div className="text-slate-500 py-8 text-center text-sm">
        Loading environment...
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
        {error}
      </div>
    );
  }

  if (!env) return null;

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-lg border border-slate-200 p-4">
        <h2 className="text-sm font-medium text-slate-700 mb-2">Pipeline</h2>
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-slate-500">Pipeline default</dt>
            <dd className="font-mono text-slate-900">
              {env.default_node_env ?? (
                <span className="text-amber-700">not set</span>
              )}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Run override</dt>
            <dd className="font-mono text-slate-900">
              {env.run_node_env ?? <span className="text-slate-400">—</span>}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Pipeline</dt>
            <dd className="text-slate-900">
              {env.pipeline_name ?? env.pipeline_id}
            </dd>
          </div>
        </dl>
        {!env.default_node_env && (
          <p className="mt-3 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
            This pipeline has no{" "}
            <code className="bg-amber-100 px-1 rounded">default_node_env</code>.
            Reload the pipeline YAML or set a profile on individual nodes.
          </p>
        )}
      </div>

      {env.nodes.map((node) => (
        <div
          key={node.node_id}
          className="bg-white rounded-lg border border-slate-200 overflow-hidden"
        >
          <div className="px-4 py-3 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <NodeStatusBadge status={node.execution_status} />
              <span className="text-sm font-medium text-slate-800">
                {node.node_id}
              </span>
              <span className="text-xs text-slate-400">{node.node_type}</span>
            </div>
            <div className="text-sm text-slate-600">
              Profile:{" "}
              <span className="font-mono font-medium text-slate-900">
                {node.profile_name ?? "—"}
              </span>
              {node.profile_name && !node.profile_exists && (
                <span className="ml-2 text-amber-700 text-xs">missing</span>
              )}
            </div>
          </div>

          {node.warnings.length > 0 && (
            <div className="px-4 py-3 bg-amber-50 border-b border-amber-100 space-y-1">
              {node.warnings.map((w) => (
                <p
                  key={w}
                  className="text-xs text-amber-900 flex items-start gap-1.5"
                >
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  {w}
                </p>
              ))}
            </div>
          )}

          <div className="px-4 py-3">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-500">
                  <th className="pb-2 font-medium">Variable</th>
                  <th className="pb-2 font-medium">Effective value</th>
                  <th className="pb-2 font-medium w-20">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {node.variables.map((v) => (
                  <tr key={v.key}>
                    <td className="py-2 pr-4 text-slate-700">
                      {labelForKey(v.key)}
                      <div className="text-xs text-slate-400 font-mono">
                        {v.key}
                      </div>
                    </td>
                    <td className="py-2 pr-4 font-mono text-xs">
                      {!v.configured ? (
                        <span className="text-red-600">not set</span>
                      ) : v.is_secret ? (
                        <span className="text-slate-600">
                          {v.value_masked ?? "••••"}
                        </span>
                      ) : (
                        <span className="text-slate-800 break-all">
                          {v.value}
                        </span>
                      )}
                    </td>
                    <td className="py-2 text-xs text-slate-500">
                      {v.source ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}

      <p className="text-xs text-slate-500">
        Edit profiles under{" "}
        <Link
          to="/node-envs"
          className="text-concierge-600 hover:underline inline-flex items-center gap-0.5"
        >
          Node Environments <ExternalLink className="w-3 h-3" />
        </Link>
        . Secret values show masked previews only.
      </p>
    </div>
  );
}
