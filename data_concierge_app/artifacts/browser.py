"""List and read text artifacts for a pipeline run (local storage)."""

from __future__ import annotations

import json
import mimetypes
from dataclasses import dataclass
from pathlib import Path

from data_concierge_app.engine.materializer import Materializer
from data_concierge_app.schemas.artifact import ArtifactContentResponse, ArtifactFileEntry, ArtifactListResponse
from data_concierge_app.settings import get_settings

TEXT_EXTENSIONS = {
    ".json",
    ".yaml",
    ".yml",
    ".txt",
    ".md",
    ".html",
    ".htm",
    ".jsonl",
    ".xml",
    ".csv",
    ".log",
}
MAX_PREVIEW_BYTES = 512_000


@dataclass(frozen=True)
class _Root:
    label: str
    path: Path


def _is_previewable(path: Path) -> bool:
    if path.suffix.lower() in TEXT_EXTENSIONS:
        return True
    return path.name in ("manifest.yaml", "entities.jsonl")


def _media_type(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "text/plain"


def _discover_roots(pipeline_id: str, run_id: str, pipeline_name: str) -> list[_Root]:
    settings = get_settings()
    roots: list[_Root] = []
    run_base = Path(settings.ARTIFACT_LOCAL_ROOT) / pipeline_id / run_id

    if run_base.is_dir():
        for sub in ("parallel", "crawl"):
            p = run_base / sub
            if p.is_dir():
                roots.append(_Root(label=sub, path=p.resolve()))
        for f in sorted(run_base.glob("*.json")):
            if f.is_file():
                roots.append(_Root(label=f"materialized/{f.name}", path=f.resolve()))

    bronze_parent = Path(settings.ARTIFACT_LOCAL_ROOT) / "bronze" / "crawl" / pipeline_name
    if bronze_parent.is_dir():
        short = run_id[:8]
        for d in sorted(bronze_parent.iterdir()):
            if d.is_dir() and short in d.name:
                roots.append(_Root(label=f"bronze/{d.name}", path=d.resolve()))

    return roots


def _iter_files(roots: list[_Root]) -> list[ArtifactFileEntry]:
    entries: list[ArtifactFileEntry] = []
    seen: set[str] = set()

    for root in roots:
        if root.path.is_file():
            rel = root.label
            if rel not in seen:
                seen.add(rel)
                entries.append(
                    ArtifactFileEntry(
                        path=rel,
                        name=root.path.name,
                        size_bytes=root.path.stat().st_size,
                        previewable=_is_previewable(root.path),
                        root=root.label.split("/")[0],
                    )
                )
            continue

        for file_path in sorted(root.path.rglob("*")):
            if not file_path.is_file():
                continue
            inner = file_path.relative_to(root.path).as_posix()
            rel = f"{root.label}/{inner}" if inner else root.label
            if rel in seen:
                continue
            seen.add(rel)
            entries.append(
                ArtifactFileEntry(
                    path=rel,
                    name=file_path.name,
                    size_bytes=file_path.stat().st_size,
                    previewable=_is_previewable(file_path),
                    root=root.label.split("/")[0],
                )
            )
    return entries


def _resolve_path(roots: list[_Root], relative: str) -> Path:
    rel = relative.strip().lstrip("/")
    if ".." in rel.split("/"):
        raise ValueError("invalid path")

    for root in roots:
        prefix = root.label + "/"
        if rel == root.label and root.path.is_file():
            return root.path
        if rel.startswith(prefix):
            suffix = rel[len(prefix) :]
            candidate = (root.path / suffix).resolve()
            if candidate.is_relative_to(root.path.resolve()):
                return candidate
        if root.path.is_file() and rel == root.label:
            return root.path

    raise FileNotFoundError(relative)


def list_run_artifacts(
    *,
    pipeline_id: str,
    run_id: str,
    pipeline_name: str,
) -> ArtifactListResponse:
    roots = _discover_roots(pipeline_id, run_id, pipeline_name)
    return ArtifactListResponse(run_id=run_id, files=_iter_files(roots))


def read_run_artifact(
    *,
    pipeline_id: str,
    run_id: str,
    pipeline_name: str,
    relative_path: str,
) -> ArtifactContentResponse:
    roots = _discover_roots(pipeline_id, run_id, pipeline_name)
    file_path = _resolve_path(roots, relative_path)

    if not file_path.is_file():
        raise FileNotFoundError(relative_path)

    if not _is_previewable(file_path):
        raise ValueError("file is not previewable as text")

    size = file_path.stat().st_size
    truncated = size > MAX_PREVIEW_BYTES
    raw = file_path.read_bytes()[:MAX_PREVIEW_BYTES]

    content = raw.decode("utf-8", errors="replace")
    if file_path.suffix.lower() == ".json":
        try:
            content = json.dumps(json.loads(content), indent=2)
        except json.JSONDecodeError:
            pass

    return ArtifactContentResponse(
        path=relative_path,
        content=content,
        media_type=_media_type(file_path),
        truncated=truncated,
        size_bytes=size,
    )


def hint_paths_from_materialized(pipeline_id: str, run_id: str) -> dict[str, str]:
    """Best-effort crawl_root / manifest from materialized node JSON."""
    settings = get_settings()
    out: dict[str, str] = {}
    materializer = Materializer()
    for name in ("parallel_extract", "guided_crawl"):
        path = Path(settings.ARTIFACT_LOCAL_ROOT) / pipeline_id / run_id / f"{name}.json"
        if not path.is_file():
            continue
        try:
            data = materializer.read(str(path))
        except Exception:
            continue
        if isinstance(data.get("crawl_root"), str):
            out["crawl_root"] = data["crawl_root"]
        if isinstance(data.get("manifest_path"), str):
            out["manifest_path"] = data["manifest_path"]
        if isinstance(data.get("path"), str):
            out["bronze_bundle"] = data["path"]
    return out


def _discover_step_roots(pipeline_id: str, run_id: str, pipeline_name: str, node_id: str) -> list[_Root]:
    """Discover artifact roots scoped to a single node."""
    settings = get_settings()
    roots: list[_Root] = []
    run_base = Path(settings.ARTIFACT_LOCAL_ROOT) / pipeline_id / run_id

    materialized = run_base / f"{node_id}.json"
    if materialized.is_file():
        roots.append(_Root(label=f"materialized/{materialized.name}", path=materialized.resolve()))

    node_dir = run_base / node_id
    if node_dir.is_dir():
        roots.append(_Root(label=node_id, path=node_dir.resolve()))

    for sub in ("parallel", "crawl"):
        sub_path = run_base / sub
        if sub_path.is_dir():
            roots.append(_Root(label=sub, path=sub_path.resolve()))

    return roots


def list_step_artifacts(
    *,
    pipeline_id: str,
    run_id: str,
    pipeline_name: str,
    node_id: str,
) -> ArtifactListResponse:
    roots = _discover_step_roots(pipeline_id, run_id, pipeline_name, node_id)
    return ArtifactListResponse(run_id=run_id, files=_iter_files(roots))


def read_step_artifact(
    *,
    pipeline_id: str,
    run_id: str,
    pipeline_name: str,
    node_id: str,
    relative_path: str,
) -> ArtifactContentResponse:
    roots = _discover_step_roots(pipeline_id, run_id, pipeline_name, node_id)
    file_path = _resolve_path(roots, relative_path)

    if not file_path.is_file():
        raise FileNotFoundError(relative_path)

    if not _is_previewable(file_path):
        raise ValueError("file is not previewable as text")

    size = file_path.stat().st_size
    truncated = size > MAX_PREVIEW_BYTES
    raw = file_path.read_bytes()[:MAX_PREVIEW_BYTES]

    content = raw.decode("utf-8", errors="replace")
    if file_path.suffix.lower() == ".json":
        try:
            content = json.dumps(json.loads(content), indent=2)
        except json.JSONDecodeError:
            pass

    return ArtifactContentResponse(
        path=relative_path,
        content=content,
        media_type=_media_type(file_path),
        truncated=truncated,
        size_bytes=size,
    )
