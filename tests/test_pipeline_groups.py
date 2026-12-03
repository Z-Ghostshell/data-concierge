from __future__ import annotations

from unittest.mock import MagicMock

from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.engine.parser import parse_pipeline_yaml, validate_pipeline_definition
from data_concierge_app.engine.pipeline_service import create_or_update_pipeline
from data_concierge_app.pipeline_groups import (
    UNGROUPED_SENTINEL,
    apply_group_filter,
    list_distinct_groups,
    normalize_groups,
    pipeline_groups_from_db,
)


def test_normalize_groups_trims_dedupes() -> None:
    assert normalize_groups([" a ", "b", "a", "", "  "]) == ["a", "b"]


def test_pipeline_groups_from_db_handles_none() -> None:
    assert pipeline_groups_from_db(None) == []


def test_apply_group_filter_ungrouped() -> None:
    query = MagicMock()
    apply_group_filter(query, UNGROUPED_SENTINEL)
    query.filter.assert_called_once()


def test_list_distinct_groups() -> None:
    db = MagicMock()
    db.query.return_value.all.return_value = [
        (["crawl", "prod"],),
        (["prod"],),
        ([],),
    ]
    assert list_distinct_groups(db) == ["crawl", "prod"]


def test_create_or_update_preserves_groups_on_existing() -> None:
    db = MagicMock()
    existing = Pipeline(
        id="p1",
        name="test_pipe",
        description="d",
        definition={"nodes": [], "edges": []},
        schedule_cron=None,
        enabled=True,
        context_schema=None,
        groups=["keep-me"],
    )
    db.query.return_value.filter.return_value.first.return_value = existing
    db.query.return_value.filter.return_value.delete.return_value = None

    raw = {
        "name": "test_pipe",
        "description": "updated",
        "nodes": [],
        "edges": [],
    }
    definition = parse_pipeline_yaml(raw)
    result = create_or_update_pipeline(db, definition)

    assert result.groups == ["keep-me"]
    assert result.description == "updated"


def test_create_or_update_new_pipeline_empty_groups() -> None:
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    raw = {"name": "new_pipe", "nodes": [], "edges": []}
    definition = parse_pipeline_yaml(raw)
    result = create_or_update_pipeline(db, definition)

    assert result.groups == []


def test_parse_pipeline_yaml_groups() -> None:
    raw = {
        "name": "g",
        "groups": [" a ", "b", "a"],
        "nodes": [{"id": "n1", "type": "t"}],
        "edges": [],
    }
    definition = parse_pipeline_yaml(raw)
    assert definition.groups == ["a", "b"]


def test_validate_pipeline_definition_groups_must_be_strings() -> None:
    raw = {
        "name": "g",
        "groups": ["ok", 1],
        "nodes": [{"id": "n1", "type": "t"}],
        "edges": [],
    }
    errors = validate_pipeline_definition(raw)
    assert any("groups[1]" in e for e in errors)


def test_create_or_update_applies_groups_from_yaml() -> None:
    db = MagicMock()
    existing = Pipeline(
        id="p1",
        name="test_pipe",
        description="d",
        definition={"nodes": [], "edges": []},
        schedule_cron=None,
        enabled=True,
        context_schema=None,
        groups=["old"],
    )
    db.query.return_value.filter.return_value.first.return_value = existing
    db.query.return_value.filter.return_value.delete.return_value = None

    raw = {
        "name": "test_pipe",
        "groups": ["rss", "marketing"],
        "nodes": [],
        "edges": [],
    }
    definition = parse_pipeline_yaml(raw)
    result = create_or_update_pipeline(db, definition)

    assert result.groups == ["rss", "marketing"]


def test_create_or_update_new_pipeline_groups_from_yaml() -> None:
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    raw = {
        "name": "new_pipe",
        "groups": ["example"],
        "nodes": [],
        "edges": [],
    }
    definition = parse_pipeline_yaml(raw)
    result = create_or_update_pipeline(db, definition)

    assert result.groups == ["example"]
