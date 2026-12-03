"""Resolve config file paths relative to the data-concierge project root."""

from __future__ import annotations

from pathlib import Path

import yaml

_PACKAGE_ROOT = Path(__file__).resolve().parent.parent
_CONTAINER_APP_ROOT = Path("/app")
_PIPELINES_ASSETS_ROOT = _PACKAGE_ROOT / "examples" / "pipelines"


def pipelines_asset_root() -> Path:
    """Example pipeline YAML shipped with this repository."""
    return _PIPELINES_ASSETS_ROOT


def resolve_pipeline_asset_path(*parts: str) -> Path:
    return _PIPELINES_ASSETS_ROOT.joinpath(*parts)


def _candidate_project_roots() -> list[Path]:
    """Search roots for config YAML: package checkout, cwd, container WORKDIR."""
    seen: set[Path] = set()
    roots: list[Path] = []

    def add(root: Path) -> None:
        resolved = root.resolve()
        if resolved in seen:
            return
        seen.add(resolved)
        roots.append(resolved)

    add(_PACKAGE_ROOT)
    add(Path.cwd())
    add(_CONTAINER_APP_ROOT)
    return roots


def resolve_config_path(path: str) -> Path:
    p = Path(path)
    if p.is_absolute():
        return p
    if p.is_file():
        return p.resolve()

    stripped = path.removeprefix("config/")
    for root in _candidate_project_roots():
        for candidate in (root / path, root / "config" / stripped, root / "examples" / "config" / stripped):
            if candidate.is_file():
                return candidate.resolve()

    for root in _candidate_project_roots():
        if (root / "config").is_dir():
            return (root / path).resolve()
    return (_PACKAGE_ROOT / path).resolve()


def normalize_inline_targets(targets: object) -> list[dict]:
    """Validate an inline targets list from pipeline run context."""
    if not isinstance(targets, list):
        raise ValueError("targets must be a YAML/JSON list")
    normalized: list[dict] = []
    for i, item in enumerate(targets):
        if not isinstance(item, dict):
            raise ValueError(f"targets entry {i} must be a mapping")
        normalized.append(item)
    return normalized


def load_verified_targets(path: str) -> list[dict]:
    """Load a YAML list of verified targets (property, city, state, ...)."""
    config_path = resolve_config_path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"targets config not found: {config_path}")
    with config_path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    if not isinstance(raw, list):
        raise ValueError(f"targets config must be a YAML list: {config_path}")
    targets: list[dict] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"targets config entry {i} must be a mapping")
        targets.append(item)
    return targets


def target_to_run_context(target: dict) -> dict:
    """Map a verified-targets YAML entry to a property ingest run context."""
    property_name = target.get("property")
    if not property_name or not str(property_name).strip():
        raise ValueError("target entry missing property")
    city = target.get("city")
    state = target.get("state")
    if not city or not state:
        raise ValueError(f"target entry missing city/state: {property_name!r}")

    ctx: dict = {
        "property": str(property_name).strip(),
        "city": str(city).strip(),
        "state": str(state).strip(),
    }
    if target.get("property_token"):
        ctx["property_token"] = str(target["property_token"]).strip()
    return ctx
