"""Local artifact path helpers."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from data_concierge_app.settings import Settings

BRONZE_SINK_TYPES = frozenset({"sink.gcs_write", "sink.crawl_bundle", "sink.marketing_yaml"})


def artifact_root(settings: Settings) -> Path:
    return Path(settings.ARTIFACT_LOCAL_ROOT)


def path_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    for child in path.rglob("*"):
        if child.is_file():
            total += child.stat().st_size
    return total


def top_level_usage(root: Path) -> list[tuple[str, int]]:
    if not root.is_dir():
        return []
    entries: list[tuple[str, int]] = []
    for child in sorted(root.iterdir()):
        if child.is_dir() or child.is_file():
            entries.append((child.name, path_size_bytes(child)))
    entries.sort(key=lambda item: item[1], reverse=True)
    return entries


def disk_summary(root: Path) -> dict[str, int | None]:
    if not root.exists():
        return {"total_bytes": None, "used_bytes": None, "free_bytes": None}
    usage = shutil.disk_usage(root)
    used = path_size_bytes(root)
    return {
        "total_bytes": usage.total,
        "used_bytes": used,
        "free_bytes": usage.free,
    }


def bronze_prefixes_from_definition(definition: dict) -> list[str]:
    prefixes: list[str] = []
    for node in definition.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        node_type = node.get("type", "")
        if node_type not in BRONZE_SINK_TYPES:
            continue
        params = node.get("params") or {}
        prefix = params.get("prefix")
        if isinstance(prefix, str) and prefix.strip():
            prefixes.append(prefix.strip())
    return prefixes


def find_bronze_files(root: Path, prefixes: list[str], run_id: str) -> list[Path]:
    short = run_id[:8]
    found: list[Path] = []
    seen: set[Path] = set()
    for prefix in prefixes:
        base = root / prefix
        if not base.is_dir():
            continue
        for pattern in (f"*_{short}.json", f"*_{short}.yaml", f"*_{short}.yml", f"*_{short}.md"):
            for path in base.glob(pattern):
                if path.is_file() and path not in seen:
                    seen.add(path)
                    found.append(path)
    return found


def bronze_files_matching_run_id(root: Path, run_id: str) -> list[Path]:
    """Scan bronze tree for JSON files whose payload references run_id."""
    matches: list[Path] = []
    bronze_root = root / "bronze"
    if not bronze_root.is_dir():
        return matches
    for path in bronze_root.rglob("*.json"):
        if not path.is_file():
            continue
        if run_id[:8] in path.name:
            matches.append(path)
            continue
        try:
            with open(path, encoding="utf-8") as f:
                head = f.read(4096)
            if f'"run_id": "{run_id}"' in head or f'"run_id":"{run_id}"' in head:
                matches.append(path)
        except OSError:
            continue
    return matches


def run_artifact_dir(root: Path, pipeline_id: str, run_id: str) -> Path:
    return root / pipeline_id / run_id


def delete_path(path: Path) -> int:
    if not path.exists():
        return 0
    size = path_size_bytes(path)
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()
    return size


def list_orphan_bronze_json(root: Path, known_run_ids: set[str], *, min_age_days: float) -> list[Path]:
    from datetime import UTC, datetime, timedelta

    cutoff = datetime.now(UTC) - timedelta(days=min_age_days)
    bronze_root = root / "bronze"
    if not bronze_root.is_dir():
        return []
    orphans: list[Path] = []
    for path in bronze_root.rglob("*.json"):
        if not path.is_file():
            continue
        mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
        if mtime >= cutoff:
            continue
        run_id = _run_id_from_bronze_file(path)
        if run_id is None or run_id not in known_run_ids:
            orphans.append(path)
    return orphans


def _run_id_from_bronze_file(path: Path) -> str | None:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            rid = data.get("run_id")
            if isinstance(rid, str) and rid:
                return rid
    except (OSError, json.JSONDecodeError):
        pass
    return None
