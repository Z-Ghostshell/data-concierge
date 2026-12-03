"""Minimal JSONPath extraction ($.a.b.c)."""

from __future__ import annotations

from typing import Any


def extract_value(document: Any, path: str) -> Any:
    """Extract a value using a dotted JSONPath starting with $."""
    if not path.startswith("$."):
        raise ValueError(f"unsupported path {path!r}; expected $.field...")
    if document is None:
        return None

    parts = path[2:].split(".")
    cur: Any = document
    for part in parts:
        if part == "":
            return None
        if isinstance(cur, dict):
            if part not in cur:
                return None
            cur = cur[part]
        else:
            return None
    return cur
