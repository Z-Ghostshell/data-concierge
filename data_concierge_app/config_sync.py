"""Load mounted pipeline YAML into Postgres on startup."""

from __future__ import annotations

import logging
from pathlib import Path

import click
from sqlalchemy.orm import Session

from data_concierge_app.pipeline_load import collect_yaml_paths, load_yaml_content

logger = logging.getLogger(__name__)


class ConfigSyncError(RuntimeError):
    """Raised when startup config sync fails."""


def _load_pipelines(db: Session, config_dir: Path) -> tuple[int, int]:
    loaded = 0
    for yaml_path in collect_yaml_paths(config_dir):
        result = load_yaml_content(db, str(yaml_path), yaml_path.read_text(encoding="utf-8"), update=True)
        if result.status in ("created", "updated"):
            try:
                db.commit()
            except Exception as exc:
                db.rollback()
                raise ConfigSyncError(f"failed to commit pipeline load for {yaml_path.name}: {exc}") from exc
            loaded += 1
            logger.info("Auto-loaded pipeline YAML %s (%s)", yaml_path.name, result.status)
        elif result.status == "failed":
            db.rollback()
            detail = "; ".join(result.errors) if result.errors else "unknown error"
            raise ConfigSyncError(f"failed to load pipeline YAML {yaml_path.name}: {detail}")
    return loaded, 0


def sync_pipelines_from_dir(config_dir: Path) -> int:
    """Upsert pipeline definitions from a mounted directory. Returns count loaded."""
    if not config_dir.exists():
        logger.info("Pipelines config dir missing; skipping auto-load: %s", config_dir)
        return 0

    try:
        yaml_paths = collect_yaml_paths(config_dir)
    except click.ClickException:
        logger.info("No pipeline YAML under %s; skipping auto-load", config_dir)
        return 0

    if not yaml_paths:
        return 0

    from data_concierge_app.database.connection import get_db_session

    with get_db_session() as db:
        loaded, _ = _load_pipelines(db, config_dir)
    return loaded
