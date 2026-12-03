from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from data_concierge_app.database.models.signal_entity import SignalEntity
from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.sink.signal_upsert import SignalUpsertNode


@pytest.mark.asyncio
async def test_signal_upsert_builds_keys_and_calls_repository() -> None:
    entity = SignalEntity(
        id="e1",
        slug="sample_entity",
        display_name="Sample",
        entity_type="document",
        backend_id="default",
        table_name="sig_sample_entity",
        active_read_version="0.0.0",
        active_write_version="0.0.1",
        next_version="0.0.2",
    )
    ctx = RunContext(
        run_id="run-1",
        pipeline_id="pipe-1",
        pipeline_name="test",
        params={},
    )
    node = SignalUpsertNode()
    node.params = {
        "signal_entity": "sample_entity",
        "key_field": "source_id",
        "key_prefix": "source:",
    }
    records = [{"source_id": "H1", "name": "Sample One"}]

    with (
        patch("data_concierge_app.nodes.sink.signal_upsert.get_db_session") as mock_app_db,
        patch("data_concierge_app.nodes.sink.signal_upsert.catalog.get_entity_by_slug", return_value=entity),
        patch("data_concierge_app.nodes.sink.signal_upsert.get_signal_store_session") as mock_signal_sess,
        patch("data_concierge_app.nodes.sink.signal_upsert.signal_repo.upsert_rows", return_value=1) as mock_upsert,
    ):
        mock_app_db.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_app_db.return_value.__exit__ = MagicMock(return_value=False)
        mock_signal_db = MagicMock()
        mock_signal_sess.return_value.__enter__ = MagicMock(return_value=mock_signal_db)
        mock_signal_sess.return_value.__exit__ = MagicMock(return_value=False)

        result = await node.execute(ctx, {"records": records})

    assert result["row_count"] == 1
    mock_upsert.assert_called_once()
    _db, table_name, rows = mock_upsert.call_args[0]
    assert table_name == "sig_sample_entity"
    assert mock_upsert.call_args.kwargs["version"] == "0.0.1"
    assert rows[0]["signal_key"] == "source:H1"
    assert rows[0]["payload"] == records[0]
    assert rows[0]["source_run_id"] == "run-1"


@pytest.mark.asyncio
async def test_signal_upsert_document_mode_uses_fixed_key() -> None:
    entity = SignalEntity(
        id="e2",
        slug="sample_lead",
        display_name="Sample Dev Lead",
        entity_type="document",
        backend_id="default",
        table_name="sig_sample_lead",
    )
    ctx = RunContext(
        run_id="run-2",
        pipeline_id="pipe-2",
        pipeline_name="rss_sample_lead",
        params={},
    )
    node = SignalUpsertNode()
    node.params = {
        "signal_entity": "sample_lead",
        "signal_key": "latest",
        "payload_input": "output",
    }
    output = {"metadata": {"name": "sample-lead-gen"}, "communities": []}

    with (
        patch("data_concierge_app.nodes.sink.signal_upsert.get_db_session") as mock_app_db,
        patch("data_concierge_app.nodes.sink.signal_upsert.catalog.get_entity_by_slug", return_value=entity),
        patch("data_concierge_app.nodes.sink.signal_upsert.get_signal_store_session") as mock_signal_sess,
        patch("data_concierge_app.nodes.sink.signal_upsert.signal_repo.upsert_rows", return_value=1) as mock_upsert,
    ):
        mock_app_db.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_app_db.return_value.__exit__ = MagicMock(return_value=False)
        mock_signal_db = MagicMock()
        mock_signal_sess.return_value.__enter__ = MagicMock(return_value=mock_signal_db)
        mock_signal_sess.return_value.__exit__ = MagicMock(return_value=False)

        result = await node.execute(ctx, {"output": output})

    assert result["row_count"] == 1
    _db, table_name, rows = mock_upsert.call_args[0]
    assert table_name == "sig_sample_lead"
    assert rows[0]["signal_key"] == "latest"
    assert rows[0]["payload"] == output
    assert rows[0]["source_run_id"] == "run-2"
