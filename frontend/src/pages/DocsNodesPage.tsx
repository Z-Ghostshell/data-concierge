import { useEffect, useMemo, useState } from "react";
import { api, NodeType } from "../api/client";

function categoryFromType(type: string): string {
  const dot = type.indexOf(".");
  return dot === -1 ? type : type.slice(0, dot);
}

export default function DocsNodesPage() {
  const [nodes, setNodes] = useState<NodeType[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.nodes
      .listTypes()
      .then(setNodes)
      .catch((e: unknown) =>
        setError(e instanceof Error ? e.message : "Failed to load nodes"),
      )
      .finally(() => setLoading(false));
  }, []);

  const grouped = useMemo(() => {
    const sorted = [...nodes].sort((a, b) => a.type.localeCompare(b.type));
    const map = new Map<string, NodeType[]>();
    for (const node of sorted) {
      const cat = categoryFromType(node.type);
      const list = map.get(cat) ?? [];
      list.push(node);
      map.set(cat, list);
    }
    return [...map.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [nodes]);

  if (loading) {
    return (
      <div className="text-slate-500 py-12 text-center">
        Loading node types...
      </div>
    );
  }

  if (error) {
    return <div className="text-red-600 py-12 text-center">{error}</div>;
  }

  return (
    <div className="space-y-8">
      <p className="text-sm text-slate-600">
        Built-in pipeline node types registered at runtime. Descriptions come
        from class or module docstrings in{" "}
        <code className="text-xs bg-slate-100 px-1 rounded">
          data_concierge_app/nodes
        </code>
        .
      </p>

      {grouped.map(([category, items]) => (
        <section key={category}>
          <h2 className="text-sm font-semibold text-slate-500 uppercase tracking-wide mb-3">
            {category}
          </h2>
          <ul className="space-y-4">
            {items.map((node) => (
              <li
                key={node.type}
                className="bg-white border border-slate-200 rounded-lg p-4"
              >
                <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 mb-2">
                  <code className="text-sm font-medium text-concierge-800">
                    {node.type}
                  </code>
                  <span className="text-xs text-slate-400">
                    {node.class}
                    <span className="mx-1">·</span>
                    {node.module.replace(/^data_concierge_app\.nodes\./, "")}
                  </span>
                </div>
                {node.doc ? (
                  <p className="text-sm text-slate-700 whitespace-pre-wrap">
                    {node.doc}
                  </p>
                ) : (
                  <p className="text-sm text-slate-400 italic">
                    No description.
                  </p>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
