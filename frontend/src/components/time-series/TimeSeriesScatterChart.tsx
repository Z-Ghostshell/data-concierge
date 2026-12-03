import {
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { TimeSeriesAnalyzerPoint } from "../../api/client";

function formatTimestamp(ms: number): string {
  return new Date(ms).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

interface ChartPoint {
  timestamp_ms: number;
  value: number;
  signal_key: string;
  timestamp: string;
}

interface TooltipPayload {
  payload?: ChartPoint;
}

function TimeSeriesTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: TooltipPayload[];
}) {
  if (!active || !payload?.length) return null;
  const point = payload[0]?.payload;
  if (!point) return null;
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-md">
      <div className="font-medium text-slate-900">
        {formatTimestamp(point.timestamp_ms)}
      </div>
      <div className="text-slate-700">Value: {point.value}</div>
      <div className="font-mono text-xs text-slate-500 break-all mt-1">
        {point.signal_key}
      </div>
    </div>
  );
}

interface TimeSeriesScatterChartProps {
  points: TimeSeriesAnalyzerPoint[];
  mapped: number;
  skipped: number;
}

export default function TimeSeriesScatterChart({
  points,
  mapped,
  skipped,
}: TimeSeriesScatterChartProps) {
  const chartData: ChartPoint[] = points.map((p) => ({
    timestamp_ms: p.timestamp_ms,
    value: p.value,
    signal_key: p.signal_key,
    timestamp: p.timestamp,
  }));

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-3 text-sm text-slate-600">
        <span>
          <span className="font-medium text-slate-900">{mapped}</span> point
          {mapped !== 1 ? "s" : ""} mapped
        </span>
        {skipped > 0 ? (
          <span className="text-amber-700">
            {skipped} row{skipped !== 1 ? "s" : ""} skipped (missing timestamp
            or value)
          </span>
        ) : null}
      </div>
      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white p-2">
        {chartData.length === 0 ? (
          <p className="text-sm text-slate-500 py-16 text-center">
            No points to plot. Adjust paths or sample more rows.
          </p>
        ) : (
          <ResponsiveContainer width="100%" height={448}>
            <ScatterChart margin={{ top: 16, right: 24, bottom: 16, left: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis
                type="number"
                dataKey="timestamp_ms"
                name="Time"
                tickFormatter={formatTimestamp}
                stroke="#64748b"
                fontSize={11}
                domain={["dataMin", "dataMax"]}
              />
              <YAxis
                type="number"
                dataKey="value"
                name="Value"
                stroke="#64748b"
                fontSize={11}
                domain={["auto", "auto"]}
              />
              <Tooltip content={<TimeSeriesTooltip />} />
              <Scatter name="Values" data={chartData} fill="#0284c7" />
            </ScatterChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}
