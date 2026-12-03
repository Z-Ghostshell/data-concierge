"""Sink node: finalize crawl bundle to bronze storage."""

from __future__ import annotations

import json
import logging
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.nodes.base import BaseNode
from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)


class CrawlBundleSinkNode(BaseNode):
    node_type = "sink.crawl_bundle"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        crawl_root = inputs.get("crawl_root")
        manifest_path = inputs.get("manifest_path")
        if not crawl_root or not manifest_path:
            raise ValueError("sink.crawl_bundle requires crawl_root and manifest_path from upstream")

        prefix = self.params.get("prefix", f"bronze/crawl/{ctx.pipeline_name}")
        settings = get_settings()
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        bundle_name = f"{timestamp}_{ctx.run_id[:8]}"

        summary = {
            "run_id": ctx.run_id,
            "pipeline": ctx.pipeline_name,
            "timestamp": timestamp,
            "manifest_path": manifest_path,
            "entity_count": inputs.get("entity_count", 0),
            "asset_count": inputs.get("asset_count", 0),
            "pages_visited": inputs.get("pages_visited", 0),
        }

        if settings.ARTIFACT_STORAGE == "gcs" and settings.ARTIFACT_GCS_BUCKET:
            dest_uri = self._upload_tree_gcs(
                settings.ARTIFACT_GCS_BUCKET,
                prefix,
                bundle_name,
                Path(crawl_root),
                summary,
            )
        else:
            dest_uri = self._copy_tree_local(
                settings.ARTIFACT_LOCAL_ROOT,
                prefix,
                bundle_name,
                Path(crawl_root),
                summary,
            )

        logger.info("Crawl bundle written: %s", dest_uri)
        return {
            "path": dest_uri,
            "manifest_uri": manifest_path,
            "summary": summary,
        }

    def _copy_tree_local(
        self,
        root: str,
        prefix: str,
        bundle_name: str,
        source: Path,
        summary: dict[str, Any],
    ) -> str:
        dest = Path(root) / prefix / bundle_name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(source, dest)
        summary_path = dest / "bundle_summary.json"
        summary_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
        return str(dest)

    def _upload_tree_gcs(
        self,
        bucket: str,
        prefix: str,
        bundle_name: str,
        source: Path,
        summary: dict[str, Any],
    ) -> str:
        try:
            from google.cloud import storage as gcs_storage
        except ImportError:
            settings = get_settings()
            return self._copy_tree_local(
                settings.ARTIFACT_LOCAL_ROOT,
                prefix,
                bundle_name,
                source,
                summary,
            )

        client = gcs_storage.Client()
        base_prefix = f"{prefix}/{bundle_name}"
        for path in source.rglob("*"):
            if path.is_file():
                rel = path.relative_to(source)
                blob_path = f"{base_prefix}/{rel.as_posix()}"
                blob = client.bucket(bucket).blob(blob_path)
                blob.upload_from_filename(str(path))
        summary_blob = client.bucket(bucket).blob(f"{base_prefix}/bundle_summary.json")
        summary_blob.upload_from_string(
            json.dumps(summary, default=str),
            content_type="application/json",
        )
        return f"gs://{bucket}/{base_prefix}"
