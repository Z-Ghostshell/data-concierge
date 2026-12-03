import { ChevronRight } from "lucide-react";
import { useEffect } from "react";
import type { PipelineDetail } from "../api/client";
import { useRunParameters } from "../hooks/useRunParameters";
import RunParametersForm from "./RunParametersForm";

type Props = {
  pipeline: PipelineDetail;
  nodeEnvNames: string[];
  onContextChange?: (context: Record<string, unknown>) => void;
};

export default function RunParametersPanel({
  pipeline,
  nodeEnvNames,
  onContextChange,
}: Props) {
  const { fields, form, setField, context, issues } = useRunParameters(
    pipeline,
    nodeEnvNames,
  );

  useEffect(() => {
    onContextChange?.(context);
  }, [context, onContextChange]);

  return (
    <details className="group bg-white rounded-lg border border-slate-200 p-4 mb-6">
      <summary className="flex cursor-pointer list-none items-center gap-2 text-sm font-medium text-slate-700 [&::-webkit-details-marker]:hidden">
        <ChevronRight className="h-4 w-4 shrink-0 text-slate-400 transition-transform group-open:rotate-90" />
        Run parameters
      </summary>
      <div className="mt-3 border-t border-slate-100 pt-3">
        <p className="text-xs text-slate-500 mb-4">
          Dynamic values passed as run{" "}
          <span className="font-mono">context</span>. Node params like{" "}
          <span className="font-mono">{`{{ ctx.extraction_spec_path }}`}</span>{" "}
          are resolved from these fields at execution time. Values are saved in
          your browser for this pipeline.
        </p>
        <RunParametersForm
          fields={fields}
          form={form}
          onChange={setField}
          issues={issues}
        />
      </div>
    </details>
  );
}
