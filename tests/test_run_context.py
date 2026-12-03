from __future__ import annotations

from data_concierge_app.run_context import defaults_from_schema, merge_run_context


def test_defaults_from_schema_coerces_types() -> None:
    schema = {
        "output_basename": {"type": "string", "default": "sample-lead-gen"},
        "max_communities": {"type": "integer", "default": "40"},
        "ai": {
            "type": "object",
            "default": {"model_id": "gemini-2.5-flash", "temperature": 0.4},
        },
        "sources": {
            "type": "array",
            "default": [{"name": "HN", "url": "https://example.com/feed.rss"}],
        },
        "enabled": {"type": "boolean", "default": "true"},
        "hint_only": {"type": "string", "placeholder": "not-a-default"},
    }
    defaults = defaults_from_schema(schema)
    assert defaults["output_basename"] == "sample-lead-gen"
    assert defaults["max_communities"] == 40
    assert defaults["ai"]["model_id"] == "gemini-2.5-flash"
    assert len(defaults["sources"]) == 1
    assert defaults["enabled"] is True
    assert "hint_only" not in defaults


def test_merge_run_context_user_overrides_defaults() -> None:
    schema = {
        "output_basename": {"type": "string", "default": "sample-lead-gen"},
        "max_communities": {"type": "integer", "default": 40},
    }
    merged = merge_run_context(schema, {"output_basename": "custom-name"})
    assert merged["output_basename"] == "custom-name"
    assert merged["max_communities"] == 40


def test_merge_run_context_empty_user_gets_defaults() -> None:
    schema = {
        "output_basename": {"type": "string", "default": "sample-lead-gen"},
    }
    assert merge_run_context(schema, {}) == {"output_basename": "sample-lead-gen"}
    assert merge_run_context(schema, None) == {"output_basename": "sample-lead-gen"}


def test_merge_run_context_ignores_null_schema_defaults() -> None:
    """Pydantic ContextFieldSchema uses default=null for optional fields without YAML default."""
    schema = {
        "geo_cell": {"type": "string", "default": "south_florida"},
        "category": {"type": "string", "required": False, "default": None},
        "rank_gte": {"type": "number", "required": False, "default": None},
    }
    merged = merge_run_context(schema, {})
    assert merged == {"geo_cell": "south_florida"}
    assert "category" not in merged
    assert "rank_gte" not in merged
