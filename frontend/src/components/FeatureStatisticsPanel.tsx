import { ChevronDown, ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";
import {
  cellValue,
  columnSortKey,
  computeStatsSummary,
  DEFAULT_VISIBLE_COLUMN_IDS,
  formatTopValues,
  parseFeatureStatistics,
  rowHighlightClass,
  sortFeatureStatsRows,
  STATS_COLUMNS,
  type FeatureStatsRow,
  type FeatureStatsSortKey,
  type StatsColumnId,
} from "../lib/featureStatistics";

interface FeatureStatisticsPanelProps {
  statistics: Record<string, unknown> | null | undefined;
  sampleSize?: number | null;
  snapshotAt?: string | null;
}

type SortState = { key: FeatureStatsSortKey; asc: boolean };

function SummaryChip({
  label,
  value,
}: {
  label: string;
  value: string | number;
}) {
  return (
    <div className="bg-white border border-slate-200 rounded-lg px-3 py-2 min-w-[120px]">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="text-lg font-semibold text-slate-900">{value}</p>
    </div>
  );
}

function FeatureRow({
  row,
  expanded,
  onToggle,
  visibleColumns,
  colSpan,
}: {
  row: FeatureStatsRow;
  expanded: boolean;
  onToggle: () => void;
  visibleColumns: StatsColumnId[];
  colSpan: number;
}) {
  const hasTopValues = row.topValues.length > 0;
  const highlight = rowHighlightClass(row.nullRate);
  const showTopValuesCol = visibleColumns.includes("topValues");

  return (
    <>
      <tr
        className={`border-t border-slate-100 ${highlight} ${hasTopValues && showTopValuesCol ? "cursor-pointer hover:bg-slate-50" : ""}`}
        onClick={hasTopValues && showTopValuesCol ? onToggle : undefined}
      >
        {visibleColumns.map((colId) => (
          <td
            key={colId}
            className={`px-3 py-2 text-slate-700 ${
              colId === "feature"
                ? "font-medium text-slate-900"
                : colId === "path"
                  ? "font-mono text-xs text-slate-600 max-w-[140px] truncate"
                  : colId === "type"
                    ? ""
                    : colId === "topValues"
                      ? "text-xs text-slate-600 max-w-[200px] truncate"
                      : "tabular-nums text-sm"
            }`}
            title={
              colId === "path"
                ? row.path
                : colId === "topValues"
                  ? formatTopValues(row.topValues, 10)
                  : undefined
            }
          >
            {colId === "feature" ? (
              <span className="inline-flex items-center gap-1">
                {hasTopValues &&
                  showTopValuesCol &&
                  (expanded ? (
                    <ChevronDown className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  ) : (
                    <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  ))}
                {row.name}
              </span>
            ) : colId === "type" ? (
              <span className="text-xs bg-slate-100 text-slate-700 px-2 py-0.5 rounded">
                {row.dtype}
              </span>
            ) : (
              cellValue(row, colId)
            )}
          </td>
        ))}
      </tr>
      {expanded && hasTopValues && showTopValuesCol && (
        <tr className={`border-t border-slate-100 ${highlight}`}>
          <td colSpan={colSpan} className="px-3 py-2 bg-slate-50/80">
            <p className="text-xs font-medium text-slate-600 mb-1">
              Top values
            </p>
            <ul className="text-xs text-slate-700 space-y-0.5">
              {row.topValues.map((tv) => (
                <li key={`${tv.value}-${tv.count}`}>
                  <span className="font-mono">{tv.value}</span>
                  <span className="text-slate-500"> — {tv.count} rows</span>
                </li>
              ))}
            </ul>
          </td>
        </tr>
      )}
    </>
  );
}

export default function FeatureStatisticsPanel({
  statistics,
  sampleSize,
  snapshotAt,
}: FeatureStatisticsPanelProps) {
  const [sort, setSort] = useState<SortState>({ key: "name", asc: true });
  const [expandedRows, setExpandedRows] = useState<Set<string>>(new Set());
  const [showExtended, setShowExtended] = useState(false);

  const visibleColumns = useMemo(() => {
    if (showExtended) return STATS_COLUMNS.map((c) => c.id);
    return DEFAULT_VISIBLE_COLUMN_IDS;
  }, [showExtended]);

  const parsed = useMemo(
    () => parseFeatureStatistics(statistics),
    [statistics],
  );
  const sorted = useMemo(
    () => sortFeatureStatsRows(parsed, sort.key, sort.asc),
    [parsed, sort],
  );
  const summary = useMemo(() => computeStatsSummary(parsed), [parsed]);

  const toggleSort = (columnId: StatsColumnId) => {
    const key = columnSortKey(columnId);
    if (!key) return;
    setSort((prev) =>
      prev.key === key ? { key, asc: !prev.asc } : { key, asc: key === "name" },
    );
  };

  const toggleRow = (name: string) => {
    setExpandedRows((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  };

  if (!statistics || parsed.length === 0) {
    return (
      <div className="text-sm text-slate-500 py-8 text-center border border-slate-200 rounded-lg bg-slate-50">
        Run Execute to compute statistics.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-3 items-end">
        <SummaryChip label="Features" value={summary.featureCount} />
        {sampleSize != null && (
          <SummaryChip label="Sample size" value={sampleSize} />
        )}
        <SummaryChip label="With missing values" value={summary.withMissing} />
        <SummaryChip label="Fully missing" value={summary.fullyMissing} />
        {summary.constantFeatures > 0 && (
          <SummaryChip label="Constant" value={summary.constantFeatures} />
        )}
        {snapshotAt && (
          <div className="text-xs text-slate-500 pb-2">
            Snapshot {new Date(snapshotAt).toLocaleString()}
          </div>
        )}
        <button
          type="button"
          onClick={() => setShowExtended((v) => !v)}
          className="ml-auto text-sm border border-slate-200 px-3 py-2 rounded-lg hover:bg-slate-50 text-slate-700"
        >
          {showExtended ? "Hide extended columns" : "Show extended columns"}
        </button>
      </div>

      <p className="text-xs text-slate-500">
        Extended metrics include mean, std, percentiles, zero/invalid/outlier
        rates, and categorical rarity. Snapshot drift vs a prior run and feature
        correlations are not computed yet.
      </p>

      <div className="bg-white rounded-lg border border-slate-200 overflow-x-auto">
        <table className="w-full text-sm min-w-[900px]">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              {visibleColumns.map((colId) => {
                const col = STATS_COLUMNS.find((c) => c.id === colId);
                const sortKey = columnSortKey(colId);
                if (sortKey) {
                  const active = sort.key === sortKey;
                  const arrow = active ? (sort.asc ? " ↑" : " ↓") : "";
                  return (
                    <th key={colId} className="text-left px-3 py-2 font-medium">
                      <button
                        type="button"
                        onClick={() => toggleSort(colId)}
                        className="hover:text-concierge-700 text-left"
                      >
                        {col?.label}
                        {arrow}
                      </button>
                    </th>
                  );
                }
                return (
                  <th key={colId} className="text-left px-3 py-2 font-medium">
                    {col?.label}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {sorted.map((row) => (
              <FeatureRow
                key={row.name}
                row={row}
                expanded={expandedRows.has(row.name)}
                onToggle={() => toggleRow(row.name)}
                visibleColumns={visibleColumns}
                colSpan={visibleColumns.length}
              />
            ))}
          </tbody>
        </table>
      </div>

      <details className="text-sm">
        <summary className="cursor-pointer text-slate-600 hover:text-concierge-600">
          Show raw JSON
        </summary>
        <pre className="mt-2 overflow-auto text-xs border border-slate-200 rounded-lg p-3 bg-slate-50 text-slate-800 max-h-64">
          {JSON.stringify(statistics, null, 2)}
        </pre>
      </details>
    </div>
  );
}
