"""File node: ingest CSV files (e.g., tabular benchmark reports)."""

from __future__ import annotations

import csv
import logging
from typing import Any

from data_concierge_app.config_paths import resolve_config_path
from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class CsvIngestNode(BaseNode):
    node_type = "file.csv_ingest"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        file_path = self.params.get("file_path", "")
        delimiter = self.params.get("delimiter", ",")
        encoding = self.params.get("encoding", "utf-8")
        skip_rows = self.params.get("skip_rows", 0)
        column_mapping = self.params.get("column_mapping", {})

        if not file_path:
            file_path = inputs.get("file_path", "")
        if not file_path:
            raise ValueError("file.csv_ingest requires 'file_path' param or input")

        path = resolve_config_path(str(file_path))
        if not path.is_file():
            raise FileNotFoundError(f"CSV file not found: {file_path}")

        with open(path, encoding=encoding) as f:
            for _ in range(skip_rows):
                next(f)

            reader = csv.DictReader(f, delimiter=delimiter)
            records = []
            for row in reader:
                if column_mapping:
                    mapped = {}
                    for csv_col, canonical_col in column_mapping.items():
                        if csv_col in row:
                            mapped[canonical_col] = row[csv_col]
                    for key, val in row.items():
                        if key not in column_mapping:
                            mapped[key] = val
                    records.append(mapped)
                else:
                    records.append(dict(row))

        logger.info("Ingested %d records from %s", len(records), file_path)

        return {
            "records": records,
            "count": len(records),
            "source_file": str(path),
            "columns": list(records[0].keys()) if records else [],
        }
