from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.file.xlsx_ingest import XlsxIngestNode


def _write_fixture(path: Path) -> None:
    wb = Workbook()
    pivot = wb.active
    pivot.title = "Pivot"
    pivot.append(["Row Labels", "Count of Sample Name"])
    pivot.append(["Independent", "8400"])

    existing = wb.create_sheet("Existing")
    existing.append(["Sample Name", "City", "State", "Rooms"])
    existing.append(["Sample Alpha", "Boston", "MA", 100])
    existing.append(["Sample Beta", "Cambridge", "MA", 200])
    existing.append(["", "", "", ""])

    wb.save(path)
    wb.close()


@pytest.mark.asyncio
async def test_xlsx_ingest_reads_named_sheet(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "samples.xlsx"
    _write_fixture(xlsx_path)

    node = XlsxIngestNode()
    node.params = {
        "file_path": str(xlsx_path),
        "sheet_name": "Existing",
    }
    ctx = RunContext(
        run_id="run-xlsx",
        pipeline_id="p",
        pipeline_name="sample_list_costr_injection",
        params={},
    )

    result = await node.execute(ctx, {})

    assert result["count"] == 2
    assert result["sheet_name"] == "Existing"
    assert result["columns"] == ["Sample Name", "City", "State", "Rooms"]
    assert result["records"][0]["Sample Name"] == "Sample Alpha"
    assert result["records"][0]["Rooms"] == 100


@pytest.mark.asyncio
async def test_xlsx_ingest_applies_column_mapping(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "samples.xlsx"
    _write_fixture(xlsx_path)

    node = XlsxIngestNode()
    node.params = {
        "file_path": str(xlsx_path),
        "sheet_name": "Existing",
        "column_mapping": {
            "Sample Name": "name",
            "City": "city",
        },
    }
    ctx = RunContext(
        run_id="run-xlsx",
        pipeline_id="p",
        pipeline_name="sample_list_costr_injection",
        params={},
    )

    result = await node.execute(ctx, {})

    assert result["records"][0]["name"] == "Sample Alpha"
    assert result["records"][0]["city"] == "Boston"
    assert result["records"][0]["State"] == "MA"


@pytest.mark.asyncio
async def test_xlsx_ingest_missing_sheet_raises(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "samples.xlsx"
    _write_fixture(xlsx_path)

    node = XlsxIngestNode()
    node.params = {
        "file_path": str(xlsx_path),
        "sheet_name": "Missing",
    }
    ctx = RunContext(
        run_id="run-xlsx",
        pipeline_id="p",
        pipeline_name="sample_list_costr_injection",
        params={},
    )

    with pytest.raises(ValueError, match="Sheet 'Missing' not found"):
        await node.execute(ctx, {})
