from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from data_concierge_app.engine.parser import parse_pipeline_yaml
from data_concierge_app.engine.pipeline_service import (
    PipelineAlreadyExistsError,
    _definition_to_dict,
    load_pipeline,
)


def _sample_raw() -> dict:
    return {
        "name": "llm_based_site_crawler",
        "description": "Guided LLM site crawl",
        "default_node_env": "default",
        "nodes": [
            {
                "id": "guided_crawl",
                "type": "crawler.guided_extract",
                "params": {"extraction_spec_path": "{{ ctx.extraction_spec_path }}"},
                "node_env": "staging",
            }
        ],
        "edges": [],
    }


def test_definition_to_dict_includes_node_env_fields() -> None:
    definition = parse_pipeline_yaml(_sample_raw())
    stored = _definition_to_dict(definition)
    assert stored["default_node_env"] == "default"
    assert stored["nodes"][0]["node_env"] == "staging"


def test_load_pipeline_create_then_reject_without_update() -> None:
    db = MagicMock()
    existing = MagicMock()
    definition = parse_pipeline_yaml(_sample_raw())
    pipeline = MagicMock(id="pipe-1")

    db.query.return_value.filter.return_value.first.return_value = None
    with patch(
        "data_concierge_app.engine.pipeline_service.create_or_update_pipeline",
        return_value=pipeline,
    ) as upsert:
        result, action = load_pipeline(db, definition, update=False)
        assert action == "created"
        assert result is pipeline
        upsert.assert_called_once()

    db.query.return_value.filter.return_value.first.return_value = existing
    with pytest.raises(PipelineAlreadyExistsError):
        load_pipeline(db, definition, update=False)


def test_load_pipeline_update_calls_upsert() -> None:
    db = MagicMock()
    existing = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = existing
    definition = parse_pipeline_yaml(_sample_raw())
    pipeline = MagicMock(id="pipe-1")

    with patch(
        "data_concierge_app.engine.pipeline_service.create_or_update_pipeline",
        return_value=pipeline,
    ) as upsert:
        result, action = load_pipeline(db, definition, update=True)
        assert action == "updated"
        assert result is pipeline
        upsert.assert_called_once_with(db, definition)
