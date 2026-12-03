import type { InspectorCardProps } from "../types";

export default function GenericJsonCard({ row }: InspectorCardProps) {
  return (
    <pre className="overflow-x-auto rounded-lg border border-slate-200 bg-slate-900 p-4 text-xs text-slate-100 max-h-96">
      {JSON.stringify(row.payload, null, 2)}
    </pre>
  );
}
