"""Extract time-series scatter points from signal store rows."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from data_concierge_app.feature_analyze.jsonpath_extract import extract_value
from data_concierge_app.schemas.time_series_analyzer import TimeSeriesAnalyzerConfig, TimeSeriesAnalyzerPoint
from data_concierge_app.signal_store import catalog
from data_concierge_app.signal_store import repository as signal_repo
from data_concierge_app.signal_store.connection import get_signal_store_session
from data_concierge_app.signal_store.repository import TIME_SERIES_LIST_ROWS_LIMIT
from data_concierge_app.signal_store.version_service import resolve_read_version

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
)


def effective_time_series_config(stored: dict[str, Any] | None) -> TimeSeriesAnalyzerConfig:
    if stored is None:
        return TimeSeriesAnalyzerConfig()
    return TimeSeriesAnalyzerConfig.model_validate(stored)


def _coerce_timestamp(value: Any) -> tuple[float, str] | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        f = float(value)
        if f != f:
            return None
        ms = f if f > 1e12 else f * 1000.0
        dt = datetime.fromtimestamp(ms / 1000.0, tz=UTC)
        return ms, dt.isoformat()
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            ms = dt.timestamp() * 1000.0
            return ms, dt.isoformat()
        except ValueError:
            pass
        for fmt in _DATE_FORMATS:
            try:
                dt = datetime.strptime(s, fmt).replace(tzinfo=UTC)
                ms = dt.timestamp() * 1000.0
                return ms, dt.isoformat()
            except ValueError:
                continue
        try:
            f = float(s)
            if f != f:
                return None
            ms = f if f > 1e12 else f * 1000.0
            dt = datetime.fromtimestamp(ms / 1000.0, tz=UTC)
            return ms, dt.isoformat()
        except ValueError:
            return None
    return None


def _coerce_value(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        f = float(value)
        return f if f == f else None
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        try:
            return float(s)
        except ValueError:
            return None
    return None


def extract_time_series_points(
    db: Session,
    slug: str,
    *,
    limit: int = 100,
    key_prefix: str | None = None,
) -> tuple[list[TimeSeriesAnalyzerPoint], int, int, int, TimeSeriesAnalyzerConfig]:
    entity = catalog.get_entity_by_slug(db, slug, active_only=True)
    if entity is None:
        raise ValueError(f"Signal entity {slug!r} not found")

    config = effective_time_series_config(entity.time_series_analyzer_config)
    read_version = resolve_read_version(entity)

    with get_signal_store_session() as signal_db:
        items, total = signal_repo.list_rows(
            signal_db,
            entity.table_name,
            version=read_version,
            limit=limit,
            offset=0,
            key_prefix=key_prefix,
            max_limit=TIME_SERIES_LIST_ROWS_LIMIT,
        )

    points: list[TimeSeriesAnalyzerPoint] = []
    skipped = 0
    for row in items:
        payload = row.get("payload")
        if not isinstance(payload, dict):
            skipped += 1
            continue

        ts_raw = extract_value(payload, config.timestamp_path)
        val_raw = extract_value(payload, config.value_path)
        ts = _coerce_timestamp(ts_raw)
        val = _coerce_value(val_raw)
        if ts is None or val is None:
            skipped += 1
            continue

        timestamp_ms, timestamp_iso = ts
        points.append(
            TimeSeriesAnalyzerPoint(
                signal_key=row["signal_key"],
                timestamp=timestamp_iso,
                timestamp_ms=timestamp_ms,
                value=val,
            )
        )

    points.sort(key=lambda p: p.timestamp_ms)
    return points, total, len(points), skipped, config
