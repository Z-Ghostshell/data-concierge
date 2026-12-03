import { ArrowLeft, Clock, Play } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, PipelineDetail as PipelineDetailType, Run } from "../api/client";
import PipelineGroupEditor from "../components/PipelineGroupEditor";
import PipelineGraph from "../components/PipelineGraph";
import RunHistoryList from "../components/RunHistoryList";
import TriggerRunModal from "../components/TriggerRunModal";
import RunParametersPanel from "../components/RunParametersPanel";
import { pipelineListHref } from "../lib/pipelineListFilters";

export default function PipelineDetail() {
  const { id } = useParams<{ id: string }>();
  const [pipeline, setPipeline] = useState<PipelineDetailType | null>(null);
  const [allGroups, setAllGroups] = useState<string[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [nodeEnvNames, setNodeEnvNames] = useState<string[]>([]);
  const [runContext, setRunContext] = useState<Record<string, unknown>>({});
  const [loading, setLoading] = useState(true);
  const [triggerModalOpen, setTriggerModalOpen] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    const [p, r, envs, groups] = await Promise.all([
      api.pipelines.get(id),
      api.runs.listForPipeline(id),
      api.nodeEnvs.list(),
      api.pipelines.listGroups(),
    ]);
    setPipeline(p);
    setRuns(r);
    setNodeEnvNames(envs.map((e) => e.name));
    setAllGroups(groups);
    setLoading(false);
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const triggerRun = async (
    context: Record<string, unknown>,
    nodeEnv: string | null,
  ) => {
    if (!id) return;
    await api.runs.trigger(id, context, undefined, nodeEnv ?? undefined);
    await load();
  };

  if (loading || !pipeline) {
    return <div className="text-slate-500 py-12 text-center">Loading...</div>;
  }

  return (
    <div>
      <Link
        to={pipelineListHref()}
        className="text-sm text-slate-500 hover:text-concierge-600 flex items-center gap-1 mb-4"
      >
        <ArrowLeft className="w-4 h-4" /> Back to pipelines
      </Link>

      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">
            {pipeline.name}
          </h1>
          {pipeline.description && (
            <p className="text-sm text-slate-500 mt-1">
              {pipeline.description}
            </p>
          )}
          {pipeline.schedule_cron && (
            <p className="text-xs text-slate-400 mt-1 flex items-center gap-1">
              <Clock className="w-3.5 h-3.5" /> Schedule:{" "}
              {pipeline.schedule_cron}
            </p>
          )}
          {pipeline.definition.default_node_env && (
            <p className="text-xs text-slate-500 mt-1">
              Default node env:{" "}
              <span className="font-mono bg-slate-100 px-1.5 py-0.5 rounded">
                {pipeline.definition.default_node_env}
              </span>
            </p>
          )}
          {id && (
            <PipelineGroupEditor
              pipelineId={id}
              groups={pipeline.groups}
              allGroups={allGroups}
              onChange={(groups) => {
                setPipeline((prev) => (prev ? { ...prev, groups } : prev));
                void api.pipelines.listGroups().then(setAllGroups);
              }}
            />
          )}
        </div>
        <button
          onClick={() => setTriggerModalOpen(true)}
          className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-concierge-600 text-white hover:bg-concierge-700 text-sm font-medium"
        >
          <Play className="w-4 h-4" />
          Trigger Run
        </button>
      </div>

      <RunParametersPanel
        pipeline={pipeline}
        nodeEnvNames={nodeEnvNames}
        onContextChange={setRunContext}
      />

      <TriggerRunModal
        pipeline={pipeline}
        nodeEnvNames={nodeEnvNames}
        open={triggerModalOpen}
        onClose={() => setTriggerModalOpen(false)}
        onSubmit={triggerRun}
        initialContext={runContext}
      />

      <div className="bg-white rounded-lg border border-slate-200 p-4 mb-6">
        <h2 className="text-sm font-medium text-slate-700 mb-3">
          Pipeline Graph
        </h2>
        <div className="h-80">
          <PipelineGraph
            nodes={pipeline.definition.nodes}
            edges={pipeline.definition.edges}
            defaultNodeEnv={pipeline.definition.default_node_env}
          />
        </div>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 p-4 mb-6">
        <h2 className="text-sm font-medium text-slate-700 mb-3">Nodes</h2>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-slate-500 border-b border-slate-100">
              <th className="pb-2 font-medium">ID</th>
              <th className="pb-2 font-medium">Type</th>
              <th className="pb-2 font-medium">Effective node env</th>
              <th className="pb-2 font-medium">Ctx bindings</th>
            </tr>
          </thead>
          <tbody>
            {pipeline.definition.nodes.map((n) => {
              const effective =
                n.node_env || pipeline.definition.default_node_env || "—";
              const paramStr = JSON.stringify(n.params);
              const ctxRefs = [
                ...paramStr.matchAll(/\{\{\s*ctx\.(\w+)\s*\}\}/g),
              ].map((m) => m[1]);
              const envBound =
                !effective ||
                effective === "—" ||
                nodeEnvNames.includes(String(effective));
              return (
                <tr
                  key={n.id}
                  className="border-b border-slate-50 last:border-0"
                >
                  <td className="py-2 font-mono text-slate-800">{n.id}</td>
                  <td className="py-2 text-slate-600">{n.type}</td>
                  <td className="py-2 font-mono text-slate-600">
                    {effective}
                    {!envBound && (
                      <span className="block text-[10px] text-amber-700">
                        profile not bound
                      </span>
                    )}
                  </td>
                  <td className="py-2 font-mono text-xs text-slate-500">
                    {ctxRefs.length
                      ? ctxRefs.map((k) => `ctx.${k}`).join(", ")
                      : "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="bg-white rounded-lg border border-slate-200">
        <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
          <h2 className="text-sm font-medium text-slate-700">Run History</h2>
          <Link
            to="/runs"
            className="text-xs text-concierge-600 hover:underline"
          >
            All runs
          </Link>
        </div>
        <RunHistoryList runs={runs} emptyMessage="No runs yet" />
      </div>
    </div>
  );
}
