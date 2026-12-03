"""Extract geo map points from signal store rows."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from data_concierge_app.feature_analyze.jsonpath_extract import extract_value
from data_concierge_app.schemas.geo_analyzer import GeoAnalyzerConfig, GeoAnalyzerPoint
from data_concierge_app.signal_store import catalog
from data_concierge_app.signal_store import repository as signal_repo
from data_concierge_app.signal_store.connection import get_signal_store_session
from data_concierge_app.signal_store.version_service import resolve_read_version


def effective_geo_config(stored: dict[str, Any] | None) -> GeoAnalyzerConfig:
    if stored is None:
        return GeoAnalyzerConfig()
    return GeoAnalyzerConfig.model_validate(stored)


def _coerce_coord(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        f = float(value)
        return f if f == f else None  # NaN check
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        try:
            return float(s)
        except ValueError:
            return None
    return None


def _coerce_label(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def extract_geo_points(
    db: Session,
    slug: str,
    *,
    limit: int = 100,
    key_prefix: str | None = None,
) -> tuple[list[GeoAnalyzerPoint], int, int, int, GeoAnalyzerConfig]:
    entity = catalog.get_entity_by_slug(db, slug, active_only=True)
    if entity is None:
        raise ValueError(f"Signal entity {slug!r} not found")

    config = effective_geo_config(entity.geo_analyzer_config)
    read_version = resolve_read_version(entity)

    with get_signal_store_session() as signal_db:
        items, total = signal_repo.list_rows(
            signal_db,
            entity.table_name,
            version=read_version,
            limit=limit,
            offset=0,
            key_prefix=key_prefix,
        )

    points: list[GeoAnalyzerPoint] = []
    skipped = 0
    for row in items:
        payload = row.get("payload")
        if not isinstance(payload, dict):
            skipped += 1
            continue

        lat = _coerce_coord(extract_value(payload, config.latitude_path))
        lng = _coerce_coord(extract_value(payload, config.longitude_path))
        if lat is None or lng is None:
            skipped += 1
            continue

        label = None
        if config.label_path:
            label = _coerce_label(extract_value(payload, config.label_path))

        points.append(
            GeoAnalyzerPoint(
                signal_key=row["signal_key"],
                lat=lat,
                lng=lng,
                label=label,
            )
        )

    return points, total, len(points), skipped, config
