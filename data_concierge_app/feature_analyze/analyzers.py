"""Catalog of feature analyzer types (mirrored on FE registry)."""

from __future__ import annotations

from typing import Any

FEATURE_ANALYZERS: dict[str, dict[str, Any]] = {
    "llm_stats": {
        "label": "LLM Stats Analyzer",
        "description": "JSONPath feature extraction plan and statistics profile.",
    },
    "geo": {
        "label": "Geo Analyzer",
        "description": "Map latitude and longitude from signal payloads.",
    },
    "time_series": {
        "label": "Time Series Analyzer",
        "description": "Scatter plot of a timestamp field vs a numeric value from signal payloads.",
    },
}


def list_analyzer_definitions() -> list[dict[str, Any]]:
    return [{"id": analyzer_id, **meta} for analyzer_id, meta in FEATURE_ANALYZERS.items()]
