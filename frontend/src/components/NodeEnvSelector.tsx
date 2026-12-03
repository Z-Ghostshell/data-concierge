import { Link } from "react-router-dom";
import { effectiveDefaultNodeEnv } from "../lib/pipelineContext";
import type { PipelineDetail } from "../api/client";

type Props = {
  pipeline: PipelineDetail;
  nodeEnvNames: string[];
  value: string | null;
  onChange: (name: string | null) => void;
};

export default function NodeEnvSelector({
  pipeline,
  nodeEnvNames,
  value,
  onChange,
}: Props) {
  const pipelineDefault = pipeline.definition.default_node_env?.trim() || null;
  const effective = effectiveDefaultNodeEnv(pipeline, value);
  const missing = effective != null && !nodeEnvNames.includes(effective);

  return (
    <div className="mb-4">
      <label className="block text-xs font-medium text-slate-700 mb-1">
        Node environment
      </label>
      <select
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value.trim() || null)}
        className={`w-full border rounded-lg px-3 py-2 text-sm font-mono ${
          missing ? "border-amber-400" : "border-slate-200"
        }`}
      >
        <option value="">
          {pipelineDefault
            ? `Pipeline default (${pipelineDefault})`
            : "Pipeline default (not set in YAML)"}
        </option>
        {nodeEnvNames.map((name) => (
          <option key={name} value={name}>
            {name}
          </option>
        ))}
      </select>
      <p className="text-[11px] text-slate-500 mt-1">
        Overrides{" "}
        <code className="bg-slate-100 px-1 rounded">default_node_env</code> for
        this run. Per-node{" "}
        <code className="bg-slate-100 px-1 rounded">node_env</code> in YAML
        still wins.
        {effective && (
          <>
            {" "}
            Effective:{" "}
            <span className="font-mono text-slate-700">{effective}</span>
          </>
        )}
      </p>
      {missing && (
        <p className="text-xs text-amber-800 mt-1">
          Profile &quot;{effective}&quot; does not exist.{" "}
          <Link to="/node-envs" className="text-concierge-600 hover:underline">
            Create it
          </Link>
          .
        </p>
      )}
      {nodeEnvNames.length === 0 && (
        <p className="text-xs text-amber-800 mt-1">
          No profiles yet.{" "}
          <Link to="/node-envs" className="text-concierge-600 hover:underline">
            Add one
          </Link>
          .
        </p>
      )}
    </div>
  );
}
