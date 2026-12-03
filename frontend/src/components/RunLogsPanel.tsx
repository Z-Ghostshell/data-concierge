import { useCallback, useEffect, useRef, useState } from "react";
import { api, RunLogLine } from "../api/client";

const POLL_MS = 10_000;
const ACTIVE_STATUSES = new Set(["pending", "running"]);

type Props = {
  runId: string;
  runStatus: string;
};

function levelClass(level: string): string {
  switch (level.toUpperCase()) {
    case "ERROR":
    case "CRITICAL":
      return "text-red-400";
    case "WARNING":
      return "text-amber-300";
    default:
      return "text-slate-300";
  }
}

function formatLine(line: RunLogLine): string {
  const ts = new Date(line.ts).toISOString();
  const node = line.node_id ? `[${line.node_id}] ` : "";
  return `${ts} [${line.level}] ${node}${line.message}`;
}

export default function RunLogsPanel({ runId, runStatus }: Props) {
  const [lines, setLines] = useState<RunLogLine[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const afterSeqRef = useRef(0);
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickToBottomRef = useRef(true);

  const appendLines = useCallback((incoming: RunLogLine[]) => {
    if (incoming.length === 0) return;
    setLines((prev) => {
      const seen = new Set(prev.map((l) => l.seq));
      const merged = [...prev];
      for (const line of incoming) {
        if (!seen.has(line.seq)) {
          merged.push(line);
          seen.add(line.seq);
        }
      }
      merged.sort((a, b) => a.seq - b.seq);
      return merged;
    });
    afterSeqRef.current = incoming[incoming.length - 1]!.seq;
  }, []);

  const fetchLogs = useCallback(async () => {
    try {
      const res = await api.runs.getLogs(runId, afterSeqRef.current);
      appendLines(res.lines);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [appendLines, runId]);

  useEffect(() => {
    afterSeqRef.current = 0;
    setLines([]);
    setLoading(true);
    setError(null);
    stickToBottomRef.current = true;
    void fetchLogs();
  }, [fetchLogs, runId]);

  useEffect(() => {
    if (!ACTIVE_STATUSES.has(runStatus)) return;
    const interval = setInterval(() => {
      void fetchLogs();
    }, POLL_MS);
    return () => clearInterval(interval);
  }, [fetchLogs, runStatus]);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el || !stickToBottomRef.current) return;
    el.scrollTop = el.scrollHeight;
  }, [lines]);

  const onScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 24;
    stickToBottomRef.current = atBottom;
  };

  if (loading && lines.length === 0) {
    return (
      <div className="text-slate-500 py-8 text-center text-sm">
        Loading logs...
      </div>
    );
  }

  return (
    <div className="bg-slate-900 rounded-lg border border-slate-700 overflow-hidden">
      {error && (
        <div className="px-4 py-2 text-xs text-red-300 bg-red-950/50 border-b border-slate-700">
          {error}
        </div>
      )}
      <div
        ref={scrollRef}
        onScroll={onScroll}
        className="max-h-[32rem] overflow-y-auto p-4 font-mono text-xs leading-relaxed"
      >
        {lines.length === 0 ? (
          <div className="text-slate-500">No logs yet</div>
        ) : (
          lines.map((line) => (
            <div
              key={line.seq}
              className={`whitespace-pre-wrap break-words ${levelClass(line.level)}`}
            >
              {formatLine(line)}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
