import type { ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import type { FeatureAnalyzerDefinition } from "../../api/client";

export type FeatureAnalyzerTabId = "llm_stats" | "geo" | "time_series";

const DEFAULT_ANALYZERS: FeatureAnalyzerDefinition[] = [
  { id: "llm_stats", label: "LLM Stats Analyzer" },
  { id: "geo", label: "Geo Analyzer" },
  { id: "time_series", label: "Time Series Analyzer" },
];

function tabFromParams(params: URLSearchParams): FeatureAnalyzerTabId {
  const analyzer = params.get("analyzer");
  if (analyzer === "geo") return "geo";
  if (analyzer === "time_series") return "time_series";
  return "llm_stats";
}

interface FeatureAnalyzerTabsProps {
  analyzers?: FeatureAnalyzerDefinition[];
  children: (tab: FeatureAnalyzerTabId) => ReactNode;
}

export default function FeatureAnalyzerTabs({
  analyzers = DEFAULT_ANALYZERS,
  children,
}: FeatureAnalyzerTabsProps) {
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = tabFromParams(searchParams);

  function setTab(next: FeatureAnalyzerTabId) {
    const nextParams = new URLSearchParams(searchParams);
    if (next === "llm_stats") {
      nextParams.delete("analyzer");
    } else {
      nextParams.set("analyzer", next);
    }
    setSearchParams(nextParams, { replace: true });
  }

  return (
    <div>
      <div className="border-b border-slate-200 mb-6">
        <div className="flex gap-4">
          {analyzers.map((a) => (
            <button
              key={a.id}
              type="button"
              onClick={() => setTab(a.id as FeatureAnalyzerTabId)}
              className={`border-b-2 -mb-px py-2 text-sm font-medium ${
                tab === a.id
                  ? "border-concierge-600 text-concierge-700"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              {a.label}
            </button>
          ))}
        </div>
      </div>
      {children(tab)}
    </div>
  );
}
