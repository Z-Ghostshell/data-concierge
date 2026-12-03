"""Materialize bounded pipeline instances from a template YAML ``bounds`` map."""

from __future__ import annotations

import copy
from typing import Any


def _infer_field_type(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int) and not isinstance(value, bool):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "string"


def materialize_bound_pipeline(
    template: dict[str, Any],
    bound_name: str,
    bound_spec: dict[str, Any],
) -> dict[str, Any]:
    """Clone *template*, set pipeline name, and bake bound context into context_schema defaults."""
    out = copy.deepcopy(template)
    out.pop("bounds", None)
    out["name"] = bound_name

    if bound_spec.get("description"):
        out["description"] = bound_spec["description"]

    context = bound_spec.get("context") or bound_spec.get("defaults") or {}
    if not isinstance(context, dict):
        raise ValueError(f"bound '{bound_name}' context must be a mapping")

    schema: dict[str, Any] = dict(out.get("context_schema") or {})
    for key, value in context.items():
        field = dict(schema.get(key) or {})
        if "type" not in field:
            field["type"] = _infer_field_type(value)
        field["default"] = value
        field["required"] = False
        schema[key] = field
    out["context_schema"] = schema
    return out


def expand_pipeline_yaml(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the base template plus one dict per entry in ``bounds``."""
    if not raw:
        return []
    definitions = [raw]
    bounds = raw.get("bounds")
    if not isinstance(bounds, dict) or not bounds:
        return definitions

    for bound_name, bound_spec in bounds.items():
        if not isinstance(bound_name, str) or not bound_name.strip():
            raise ValueError("bound names must be non-empty strings")
        if not isinstance(bound_spec, dict):
            raise ValueError(f"bound '{bound_name}' must be a mapping")
        definitions.append(materialize_bound_pipeline(raw, bound_name.strip(), bound_spec))
    return definitions
