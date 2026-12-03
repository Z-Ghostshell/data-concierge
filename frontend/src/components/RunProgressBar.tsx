import type { ProgressView } from "../api/client";

function pct(processed: number | null, total: number | null): number | null {
  if (processed == null || total == null || total <= 0) return null;
  return Math.min(100, Math.round((processed / total) * 100));
}

export default function RunProgressBar({
  progress,
  compact = false,
  className = "",
}: {
  progress: ProgressView | null | undefined;
  compact?: boolean;
  className?: string;
}) {
  if (!progress) return null;

  const percent = pct(progress.processed, progress.total);
  const counter =
    progress.processed != null && progress.total != null
      ? `${progress.processed} / ${progress.total}`
      : null;

  if (compact) {
    return (
      <div className={`mt-2 ${className}`}>
        <div className="flex items-center justify-between gap-2 text-xs text-slate-500 mb-1">
          {counter && <span className="font-mono">{counter}</span>}
          {percent != null && <span>{percent}%</span>}
        </div>
        {percent != null && (
          <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-concierge-500 rounded-full transition-all duration-300"
              style={{ width: `${percent}%` }}
            />
          </div>
        )}
      </div>
    );
  }

  return (
    <div
      className={`bg-white border border-slate-200 rounded-lg p-4 ${className}`}
    >
      <div className="flex items-center justify-between gap-3 mb-2">
        <h2 className="text-sm font-medium text-slate-700">Progress</h2>
        {counter && (
          <span className="text-sm font-mono text-slate-600">{counter}</span>
        )}
      </div>
      {percent != null && (
        <div className="h-2 bg-slate-100 rounded-full overflow-hidden mb-2">
          <div
            className="h-full bg-concierge-500 rounded-full transition-all duration-300"
            style={{ width: `${percent}%` }}
          />
        </div>
      )}
      {progress.message && (
        <p className="text-xs text-slate-500 font-mono break-all">
          {progress.message}
        </p>
      )}
      {progress.phase && (
        <p className="text-xs text-slate-400 mt-1">Phase: {progress.phase}</p>
      )}
    </div>
  );
}
