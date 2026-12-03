import { FileText, FolderOpen } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, ArtifactFileEntry } from "../api/client";

type Props = {
  runId: string;
};

export default function RunArtifactsPanel({ runId }: Props) {
  const [files, setFiles] = useState<ArtifactFileEntry[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [content, setContent] = useState<string | null>(null);
  const [truncated, setTruncated] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingFile, setLoadingFile] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.runs.listArtifacts(runId);
      setFiles(res.files);
      const preferred =
        res.files.find((f) => f.path === "parallel/manifest.yaml") ??
        res.files.find((f) => f.previewable && f.path.includes("entities/")) ??
        res.files.find((f) => f.previewable);
      if (preferred) setSelected(preferred.path);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [runId]);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    if (!selected) {
      setContent(null);
      return;
    }
    const file = files.find((f) => f.path === selected);
    if (!file?.previewable) {
      setContent(null);
      return;
    }

    setLoadingFile(true);
    setError(null);
    api.runs
      .getArtifactContent(runId, selected)
      .then((res) => {
        setContent(res.content);
        setTruncated(res.truncated);
      })
      .catch((e) => {
        setContent(null);
        setError(e instanceof Error ? e.message : String(e));
      })
      .finally(() => setLoadingFile(false));
  }, [runId, selected, files]);

  if (loading) {
    return (
      <p className="text-sm text-slate-500 py-8 text-center">
        Loading artifacts…
      </p>
    );
  }

  if (files.length === 0) {
    return (
      <div className="py-8 px-4 text-center space-y-2">
        {error ? (
          <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2 text-left max-w-lg mx-auto">
            {error}
          </div>
        ) : (
          <p className="text-sm text-slate-500">
            No artifact files found for this run. Check that the run completed
            and artifact storage is reachable from the API container.
          </p>
        )}
        <p className="text-xs text-slate-400 max-w-md mx-auto">
          If the API was not rebuilt after adding artifact browsing, rebuild the
          data-concierge stack. Parallel crawls also need{" "}
          <code className="font-mono">PARALLEL_API_KEY</code> in the
          pipeline&apos;s node environment profile.
        </p>
      </div>
    );
  }

  const selectedFile = files.find((f) => f.path === selected);

  return (
    <div className="flex flex-col gap-3">
      {error && (
        <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
          {error}
        </div>
      )}

      <div className="flex gap-4 min-h-[420px]">
        <div className="w-64 shrink-0 border border-slate-200 rounded-lg overflow-hidden bg-slate-50">
          <div className="px-3 py-2 border-b border-slate-200 text-xs font-medium text-slate-600 flex items-center gap-1">
            <FolderOpen className="w-3.5 h-3.5" />
            Files ({files.length})
          </div>
          <ul className="max-h-[380px] overflow-y-auto text-xs">
            {files.map((f) => (
              <li key={f.path}>
                <button
                  type="button"
                  onClick={() => setSelected(f.path)}
                  className={`w-full text-left px-3 py-2 font-mono truncate hover:bg-white ${
                    selected === f.path
                      ? "bg-white text-concierge-700"
                      : "text-slate-700"
                  }`}
                  title={f.path}
                >
                  {f.path}
                  {!f.previewable && (
                    <span className="text-slate-400 ml-1">(binary)</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        </div>

        <div className="flex-1 border border-slate-200 rounded-lg bg-white flex flex-col min-w-0">
          <div className="px-3 py-2 border-b border-slate-200 text-xs text-slate-600 flex items-center justify-between gap-2">
            <span className="flex items-center gap-1 font-mono truncate">
              <FileText className="w-3.5 h-3.5 shrink-0" />
              {selected ?? "Select a file"}
            </span>
            {selectedFile && (
              <span className="shrink-0 text-slate-400">
                {(selectedFile.size_bytes / 1024).toFixed(1)} KB
              </span>
            )}
          </div>
          <div className="flex-1 overflow-auto p-3">
            {loadingFile && (
              <p className="text-sm text-slate-500">Loading file…</p>
            )}
            {!loadingFile && selectedFile && !selectedFile.previewable && (
              <p className="text-sm text-slate-500">
                This file is not previewable as text in the browser.
              </p>
            )}
            {!loadingFile && content !== null && (
              <>
                {truncated && (
                  <p className="text-xs text-amber-700 mb-2">
                    Preview truncated (file exceeds size limit).
                  </p>
                )}
                <pre className="text-xs font-mono text-slate-800 whitespace-pre-wrap break-words">
                  {content}
                </pre>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
