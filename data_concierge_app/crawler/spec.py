"""Load extraction specs from YAML files."""

from __future__ import annotations

from pathlib import Path

import yaml

from data_concierge_app.crawler.models import ExtractionSpec

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def resolve_spec_path(path: str) -> Path:
    p = Path(path)
    if p.is_absolute():
        return p
    if p.exists():
        return p.resolve()
    candidate = _PROJECT_ROOT / path
    if candidate.exists():
        return candidate
    return (_PROJECT_ROOT / "crawler_specs" / path).resolve()


def load_extraction_spec(path: str) -> ExtractionSpec:
    spec_path = resolve_spec_path(path)
    if not spec_path.exists():
        raise FileNotFoundError(f"extraction spec not found: {spec_path}")
    with open(spec_path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    if not isinstance(raw, dict):
        raise ValueError(f"invalid extraction spec (expected mapping): {spec_path}")
    return ExtractionSpec.model_validate(raw)
