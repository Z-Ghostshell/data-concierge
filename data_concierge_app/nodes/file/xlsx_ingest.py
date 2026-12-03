"""File node: ingest Excel (.xlsx) workbooks."""

from __future__ import annotations

import logging
from typing import Any

from openpyxl import load_workbook

from data_concierge_app.config_paths import resolve_config_path
from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


def _cell_value(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return value


def _apply_column_mapping(row: dict[str, object], column_mapping: dict[str, str]) -> dict[str, object]:
    mapped: dict[str, object] = {}
    for src_col, canonical_col in column_mapping.items():
        if src_col in row:
            mapped[canonical_col] = row[src_col]
    for key, val in row.items():
        if key not in column_mapping:
            mapped[key] = val
    return mapped


class XlsxIngestNode(BaseNode):
    node_type = "file.xlsx_ingest"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        file_path = self.params.get("file_path", "")
        sheet_name = self.params.get("sheet_name")
        header_row = int(self.params.get("header_row", 1))
        column_mapping = self.params.get("column_mapping") or {}

        if not file_path:
            file_path = inputs.get("file_path", "")
        if not file_path:
            raise ValueError("file.xlsx_ingest requires 'file_path' param or input")
        if header_row < 1:
            raise ValueError("file.xlsx_ingest header_row must be >= 1")

        path = resolve_config_path(str(file_path))
        if not path.is_file():
            raise FileNotFoundError(f"XLSX file not found: {file_path}")

        records: list[dict[str, object]] = []
        resolved_sheet = sheet_name

        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            if sheet_name:
                if sheet_name not in wb.sheetnames:
                    raise ValueError(f"Sheet {sheet_name!r} not found in {file_path}; available: {wb.sheetnames}")
                ws = wb[sheet_name]
            else:
                ws = wb.active

            resolved_sheet = ws.title
            headers: list[str] = []
            for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                if row_idx < header_row:
                    continue
                if row_idx == header_row:
                    headers = [str(cell).strip() if cell is not None else "" for cell in row]
                    continue

                if not headers:
                    break

                if not any(cell is not None and str(cell).strip() for cell in row):
                    continue

                record: dict[str, object] = {}
                for col_idx, header in enumerate(headers):
                    if not header:
                        continue
                    value = row[col_idx] if col_idx < len(row) else None
                    record[header] = _cell_value(value)

                if column_mapping:
                    record = _apply_column_mapping(record, column_mapping)
                records.append(record)
        finally:
            wb.close()

        logger.info("Ingested %d records from %s (sheet=%s)", len(records), file_path, resolved_sheet)

        return {
            "records": records,
            "count": len(records),
            "source_file": str(path),
            "columns": list(records[0].keys()) if records else [],
            "sheet_name": resolved_sheet,
        }
