"""Merge pipeline context_schema defaults with run context."""

from __future__ import annotations

import json
from typing import Any


def _coerce_default(raw: Any, field_type: str) -> Any:
    if raw is None:
        return None
    if field_type == "array":
        if isinstance(raw, list):
            return raw
        if isinstance(raw, str):
            trimmed = raw.strip()
            if trimmed.startswith("["):
                try:
                    return json.loads(trimmed)
                except json.JSONDecodeError:
                    pass
            return [line.strip() for line in raw.splitlines() if line.strip()]
        return raw
    if field_type == "object":
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str):
            trimmed = raw.strip()
            if trimmed.startswith("{"):
                try:
                    return json.loads(trimmed)
                except json.JSONDecodeError:
                    pass
        return raw
    if field_type == "integer":
        if isinstance(raw, int) and not isinstance(raw, bool):
            return raw
        return int(str(raw).strip())
    if field_type == "number":
        if isinstance(raw, int | float) and not isinstance(raw, bool):
            return raw
        return float(str(raw).strip())
    if field_type == "boolean":
        if isinstance(raw, bool):
            return raw
        s = str(raw).strip().lower()
        return s in ("true", "1", "yes")
    return raw if not isinstance(raw, str) else str(raw)


def defaults_from_schema(context_schema: dict[str, Any] | None) -> dict[str, Any]:
    """Extract coerced default values from a pipeline context_schema."""
    if not context_schema:
        return {}
    out: dict[str, Any] = {}
    for key, spec in context_schema.items():
        if not isinstance(spec, dict):
            continue
        if "default" not in spec:
            continue
        raw_default = spec["default"]
        if raw_default is None:
            continue
        field_type = str(spec.get("type", "string"))
        out[key] = _coerce_default(raw_default, field_type)
    return out


def merge_run_context(
    context_schema: dict[str, Any] | None,
    user_context: dict[str, Any] | None,
) -> dict[str, Any]:
    """Apply schema defaults; user_context overrides defaults."""
    defaults = defaults_from_schema(context_schema)
    merged = {**defaults}
    if user_context:
        for key, value in user_context.items():
            if value is None:
                continue
            if isinstance(value, str) and value.strip() == "":
                continue
            merged[key] = value
    return merged
