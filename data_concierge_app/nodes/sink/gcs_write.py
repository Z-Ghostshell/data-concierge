"""Sink node: write data to GCS (prod) or local filesystem (dev) as bronze layer."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode
from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)


class GcsWriteNode(BaseNode):
    node_type = "sink.gcs_write"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        prefix = self.params.get("prefix", f"bronze/{ctx.pipeline_name}")
        settings = get_settings()

        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        filename = f"{timestamp}_{ctx.run_id[:8]}.json"

        data_to_write = {
            "run_id": ctx.run_id,
            "pipeline": ctx.pipeline_name,
            "timestamp": timestamp,
            "data": inputs,
        }

        if settings.ARTIFACT_STORAGE == "gcs" and settings.ARTIFACT_GCS_BUCKET:
            path = self._write_gcs(settings.ARTIFACT_GCS_BUCKET, prefix, filename, data_to_write)
        else:
            path = self._write_local(settings.ARTIFACT_LOCAL_ROOT, prefix, filename, data_to_write)

        logger.info("Bronze written: %s", path)
        return {"path": path, "size_bytes": len(json.dumps(data_to_write, default=str))}

    def _write_local(self, root: str, prefix: str, filename: str, data: dict) -> str:
        dir_path = Path(root) / prefix
        dir_path.mkdir(parents=True, exist_ok=True)
        file_path = dir_path / filename
        with open(file_path, "w") as f:
            json.dump(data, f, default=str)
        return str(file_path)

    def _write_gcs(self, bucket: str, prefix: str, filename: str, data: dict) -> str:
        try:
            from google.cloud import storage as gcs_storage
        except ImportError:
            logger.warning("google-cloud-storage not installed, falling back to local")
            settings = get_settings()
            return self._write_local(settings.ARTIFACT_LOCAL_ROOT, prefix, filename, data)

        client = gcs_storage.Client()
        blob_path = f"{prefix}/{filename}"
        blob = client.bucket(bucket).blob(blob_path)
        blob.upload_from_string(json.dumps(data, default=str), content_type="application/json")
        return f"gs://{bucket}/{blob_path}"
