"""Write marketing artifacts to local storage or GCS."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)


def write_text_artifact(prefix: str, filename: str, content: str, *, content_type: str) -> str:
    settings = get_settings()
    if settings.ARTIFACT_STORAGE == "gcs" and settings.ARTIFACT_GCS_BUCKET:
        return _write_gcs_text(settings.ARTIFACT_GCS_BUCKET, prefix, filename, content, content_type)
    return _write_local_text(settings.ARTIFACT_LOCAL_ROOT, prefix, filename, content)


def _write_local_text(root: str, prefix: str, filename: str, content: str) -> str:
    dir_path = Path(root) / prefix
    dir_path.mkdir(parents=True, exist_ok=True)
    file_path = dir_path / filename
    file_path.write_text(content, encoding="utf-8")
    return str(file_path)


def _write_gcs_text(bucket: str, prefix: str, filename: str, content: str, content_type: str) -> str:
    try:
        from google.cloud import storage as gcs_storage
    except ImportError:
        logger.warning("google-cloud-storage not installed, falling back to local")
        settings = get_settings()
        return _write_local_text(settings.ARTIFACT_LOCAL_ROOT, prefix, filename, content)

    client = gcs_storage.Client()
    blob_path = f"{prefix}/{filename}"
    blob = client.bucket(bucket).blob(blob_path)
    blob.upload_from_string(content, content_type=content_type)
    return f"gs://{bucket}/{blob_path}"


def write_yaml_artifact(prefix: str, filename: str, data: dict[str, Any]) -> str:
    content = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    return write_text_artifact(prefix, filename, content, content_type="application/x-yaml")


def output_filename(output: dict[str, Any], ctx_basename: str | None) -> str:
    if ctx_basename:
        base = ctx_basename.rstrip(".yaml").rstrip(".yml")
        return f"{base}.yaml"
    meta_name = (output.get("metadata") or {}).get("name", "marketing-output")
    return f"{meta_name}.yaml"
