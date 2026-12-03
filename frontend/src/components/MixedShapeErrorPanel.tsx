import { useState } from "react";
import { formatMissPct, type MixedShapeReport } from "../lib/mixedShapeError";

interface Props {
  report: MixedShapeReport;
  className?: string;
}

export default function MixedShapeErrorPanel({
  report,
  className = "",
}: Props) {
  const [showSamples, setShowSamples] = useState(true);
  const [showKeys, setShowKeys] = useState(false);
  const { summary, features, sample_failures, payload_keys, next_steps } =
    report;
  const rowThreshold = summary.row_threshold ?? 0.2;
  const perRow = summary.per_row_feature_miss_threshold ?? rowThreshold;

  return (
    <div
      className={`rounded-lg border border-red-200 bg-red-50/80 p-4 text-sm text-red-900 ${className}`}
    >
      <h4 className="font-semibold text-red-800 mb-1">
        Mixed JSON shapes: plan does not fit sampled payloads
      </h4>
      <p className="text-red-800/90 mb-3">
        <span className="font-medium">
          {summary.bad_rows}/{summary.total_rows} rows
        </span>{" "}
        ({formatMissPct(summary.bad_row_rate)}) are bad: each misses more than{" "}
        {formatMissPct(perRow)} of {summary.feature_count ?? features.length}{" "}
        planned paths. Limit is more than {formatMissPct(rowThreshold)} bad
        rows.
      </p>

      <div className="overflow-x-auto mb-3">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="text-left text-red-700 border-b border-red-200">
              <th className="py-1 pr-3 font-medium">Feature</th>
              <th className="py-1 pr-3 font-medium">JSONPath</th>
              <th className="py-1 pr-3 font-medium text-right">Missing</th>
              <th className="py-1 font-medium text-right">Miss %</th>
            </tr>
          </thead>
          <tbody>
            {features.map((f) => (
              <tr key={f.name} className="border-b border-red-100/80">
                <td className="py-1 pr-3 font-mono">{f.name}</td>
                <td className="py-1 pr-3 font-mono text-red-800/80">
                  {f.path}
                </td>
                <td className="py-1 pr-3 text-right tabular-nums">
                  {f.miss_count}/{summary.total_rows}
                </td>
                <td className="py-1 text-right tabular-nums font-medium">
                  {formatMissPct(f.miss_rate)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {sample_failures.length > 0 && (
        <div className="mb-3">
          <button
            type="button"
            onClick={() => setShowSamples((v) => !v)}
            className="text-xs font-medium text-red-700 hover:underline"
          >
            {showSamples ? "Hide" : "Show"} sample bad rows (
            {sample_failures.length})
          </button>
          {showSamples && (
            <ul className="mt-2 space-y-1 text-xs font-mono text-red-800/90">
              {sample_failures.map((row) => (
                <li key={row.row_index}>
                  row {row.row_index}: missing{" "}
                  {row.missing_features.slice(0, 10).join(", ")}
                  {row.missing_features.length > 10
                    ? ` (+${row.missing_features.length - 10} more)`
                    : ""}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {payload_keys.length > 0 && (
        <div className="mb-3">
          <button
            type="button"
            onClick={() => setShowKeys((v) => !v)}
            className="text-xs font-medium text-red-700 hover:underline"
          >
            {showKeys ? "Hide" : "Show"} top-level payload keys
          </button>
          {showKeys && (
            <ul className="mt-2 flex flex-wrap gap-2 text-xs">
              {payload_keys.slice(0, 16).map((pk) => (
                <li
                  key={pk.key}
                  className="rounded bg-red-100/80 px-2 py-0.5 font-mono"
                >
                  {pk.key}: {formatMissPct(pk.presence_rate)}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {next_steps.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-red-800 mb-1">Next steps</p>
          <ol className="list-decimal list-inside space-y-1 text-xs text-red-800/90">
            {next_steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
