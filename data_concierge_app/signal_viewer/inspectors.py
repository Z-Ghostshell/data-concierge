"""Catalog of signal viewer inspector types (mirrored on the frontend registry)."""

from __future__ import annotations

from typing import Any

DEFAULT_INSPECTOR_ID = "generic_json"

INSPECTOR_ALIASES: dict[str, str] = {}

SIGNAL_INSPECTORS: dict[str, dict[str, Any]] = {
    "single_list_table": {
        "label": "Single List Table",
        "description": "All records in one table with JSON keyword search and per-row delete.",
    },
    "generic_json": {
        "label": "Generic JSON",
        "description": "Formatted JSON payload with key metadata.",
    },
}


def list_inspector_definitions() -> list[dict[str, Any]]:
    return [{"id": inspector_id, **meta} for inspector_id, meta in SIGNAL_INSPECTORS.items()]


def validate_inspector_id(inspector_id: str) -> str:
    normalized = inspector_id.strip()
    normalized = INSPECTOR_ALIASES.get(normalized, normalized)
    if normalized not in SIGNAL_INSPECTORS:
        known = ", ".join(sorted(SIGNAL_INSPECTORS))
        raise ValueError(f"Unknown inspector_id {inspector_id!r} (known: {known})")
    return normalized


def effective_inspector_id(stored: str | None) -> str:
    if stored is None or not stored.strip():
        return DEFAULT_INSPECTOR_ID
    normalized = stored.strip()
    return INSPECTOR_ALIASES.get(normalized, normalized)
