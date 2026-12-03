"""Row read/write against dynamic signal tables on signal-store Postgres."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from data_concierge_app.signal_store.ddl import validate_table_name
from data_concierge_app.signal_store.versioning import DEFAULT_SIGNAL_VERSION

REPLICATE_BATCH_SIZE = 1000
DEFAULT_LIST_ROWS_LIMIT = 500
TIME_SERIES_LIST_ROWS_LIMIT = 5000
_PAYLOAD_FIELD_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def _escape_like_pattern(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _payload_search_clause(field: str) -> str:
    if not _PAYLOAD_FIELD_PATTERN.match(field):
        raise ValueError(f"invalid search field: {field!r}")
    return f"payload->>'{field}' ILIKE :pattern ESCAPE '\\'"


def _row_from_mapping(row: Any) -> dict[str, Any]:
    payload = row.payload
    if isinstance(payload, str):
        payload = json.loads(payload)
    out: dict[str, Any] = {
        "signal_key": row.signal_key,
        "payload": payload,
        "updated_at": row.updated_at,
        "source_run_id": str(row.source_run_id) if row.source_run_id else None,
    }
    if hasattr(row, "version"):
        out["version"] = row.version
    return out


def sample_payloads(
    db: Session,
    table_name: str,
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
    limit: int = 100,
    key_prefix: str | None = None,
) -> list[dict[str, Any]]:
    """Return payloads from the most recently updated rows."""
    validate_table_name(table_name)
    limit = max(1, min(limit, 500))

    where = "WHERE version = :version"
    params: dict[str, Any] = {"limit": limit, "version": version}
    if key_prefix:
        where += " AND signal_key LIKE :key_prefix"
        params["key_prefix"] = f"{key_prefix}%"

    sql = f"""
SELECT payload
FROM {table_name}
{where}
ORDER BY updated_at DESC
LIMIT :limit
"""
    rows = db.execute(text(sql), params).mappings().all()
    out: list[dict[str, Any]] = []
    for row in rows:
        payload = row.payload
        if isinstance(payload, str):
            payload = json.loads(payload)
        if isinstance(payload, dict):
            out.append(payload)
    return out


def list_rows(
    db: Session,
    table_name: str,
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
    limit: int = 50,
    offset: int = 0,
    key_prefix: str | None = None,
    max_limit: int = DEFAULT_LIST_ROWS_LIMIT,
) -> tuple[list[dict[str, Any]], int]:
    validate_table_name(table_name)
    cap = max(1, max_limit)
    limit = max(1, min(limit, cap))
    offset = max(0, offset)

    where = "WHERE version = :version"
    params: dict[str, Any] = {"limit": limit, "offset": offset, "version": version}
    if key_prefix:
        where += " AND signal_key LIKE :key_prefix"
        params["key_prefix"] = f"{key_prefix}%"

    count_sql = f"SELECT COUNT(*) AS cnt FROM {table_name} {where}"
    total = db.execute(text(count_sql), params).scalar() or 0

    list_sql = f"""
SELECT signal_key, version, payload, updated_at, source_run_id
FROM {table_name}
{where}
ORDER BY updated_at DESC, signal_key
LIMIT :limit OFFSET :offset
"""
    rows = db.execute(text(list_sql), params).mappings().all()
    return [_row_from_mapping(r) for r in rows], int(total)


def search_rows(
    db: Session,
    table_name: str,
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
    q: str,
    fields: tuple[str, ...],
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    validate_table_name(table_name)
    if not fields:
        raise ValueError("At least one search field is required")

    limit = max(1, min(limit, 500))
    offset = max(0, offset)
    query = q.strip()
    if len(query) < 2:
        raise ValueError("Search query must be at least 2 characters")

    clauses = [_payload_search_clause(field) for field in fields]
    search_where = "(" + " OR ".join(clauses) + ")"
    where = f"WHERE version = :version AND {search_where}"
    params: dict[str, Any] = {
        "limit": limit,
        "offset": offset,
        "version": version,
        "pattern": f"%{_escape_like_pattern(query)}%",
    }

    count_sql = f"SELECT COUNT(*) AS cnt FROM {table_name} {where}"
    total = db.execute(text(count_sql), params).scalar() or 0

    list_sql = f"""
SELECT signal_key, version, payload, updated_at, source_run_id
FROM {table_name}
{where}
ORDER BY updated_at DESC, signal_key
LIMIT :limit OFFSET :offset
"""
    rows = db.execute(text(list_sql), params).mappings().all()
    return [_row_from_mapping(r) for r in rows], int(total)


def search_rows_json(
    db: Session,
    table_name: str,
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
    q: str,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Case-sensitive substring search anywhere in the JSON payload text."""
    validate_table_name(table_name)
    limit = max(1, min(limit, 500))
    offset = max(0, offset)
    query = q.strip()
    if not query:
        raise ValueError("Search query is required")

    where = "WHERE version = :version AND POSITION(:query IN payload::text) > 0"
    params: dict[str, Any] = {
        "limit": limit,
        "offset": offset,
        "version": version,
        "query": query,
    }

    count_sql = f"SELECT COUNT(*) AS cnt FROM {table_name} {where}"
    total = db.execute(text(count_sql), params).scalar() or 0

    list_sql = f"""
SELECT signal_key, version, payload, updated_at, source_run_id
FROM {table_name}
{where}
ORDER BY updated_at DESC, signal_key
LIMIT :limit OFFSET :offset
"""
    rows = db.execute(text(list_sql), params).mappings().all()
    return [_row_from_mapping(r) for r in rows], int(total)


def get_row(
    db: Session,
    table_name: str,
    signal_key: str,
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
) -> dict[str, Any] | None:
    validate_table_name(table_name)
    sql = f"""
SELECT signal_key, version, payload, updated_at, source_run_id
FROM {table_name}
WHERE signal_key = :signal_key AND version = :version
"""
    row = db.execute(text(sql), {"signal_key": signal_key, "version": version}).mappings().first()
    if row is None:
        return None
    return _row_from_mapping(row)


def count_rows(
    db: Session,
    table_name: str,
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
    key_prefix: str | None = None,
) -> int:
    validate_table_name(table_name)
    where = "WHERE version = :version"
    params: dict[str, Any] = {"version": version}
    if key_prefix:
        where += " AND signal_key LIKE :key_prefix"
        params["key_prefix"] = f"{key_prefix}%"
    count_sql = f"SELECT COUNT(*) AS cnt FROM {table_name} {where}"
    return int(db.execute(text(count_sql), params).scalar() or 0)


def count_all_rows(db: Session, table_name: str) -> int:
    validate_table_name(table_name)
    count_sql = f"SELECT COUNT(*) AS cnt FROM {table_name}"
    return int(db.execute(text(count_sql)).scalar() or 0)


def count_rows_by_version(db: Session, table_name: str) -> dict[str, int]:
    validate_table_name(table_name)
    sql = f"""
SELECT version, COUNT(*) AS cnt
FROM {table_name}
GROUP BY version
"""
    rows = db.execute(text(sql)).mappings().all()
    return {str(row.version): int(row.cnt) for row in rows}


def list_row_keys(
    db: Session,
    table_name: str,
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
    limit: int = 1000,
    offset: int = 0,
    key_prefix: str | None = None,
) -> list[str]:
    validate_table_name(table_name)
    limit = max(1, min(limit, 10_000))
    offset = max(0, offset)

    where = "WHERE version = :version"
    params: dict[str, Any] = {"limit": limit, "offset": offset, "version": version}
    if key_prefix:
        where += " AND signal_key LIKE :key_prefix"
        params["key_prefix"] = f"{key_prefix}%"

    sql = f"""
SELECT signal_key
FROM {table_name}
{where}
ORDER BY signal_key
LIMIT :limit OFFSET :offset
"""
    rows = db.execute(text(sql), params).mappings().all()
    return [str(row.signal_key) for row in rows]


def iter_all_rows(
    db: Session,
    table_name: str,
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
    page_size: int = 1000,
    key_prefix: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield all rows from a signal table, paginated by signal_key order."""
    validate_table_name(table_name)
    page_size = max(1, min(page_size, 5000))
    offset = 0

    where = "WHERE version = :version"
    params: dict[str, Any] = {"version": version}
    if key_prefix:
        where += " AND signal_key LIKE :key_prefix"
        params["key_prefix"] = f"{key_prefix}%"

    sql = f"""
SELECT signal_key, version, payload, updated_at, source_run_id
FROM {table_name}
{where}
ORDER BY signal_key
LIMIT :limit OFFSET :offset
"""
    while True:
        page_params = {**params, "limit": page_size, "offset": offset}
        rows = db.execute(text(sql), page_params).mappings().all()
        if not rows:
            break
        for row in rows:
            yield _row_from_mapping(row)
        if len(rows) < page_size:
            break
        offset += page_size


def list_rows_by_keys(
    db: Session,
    table_name: str,
    keys: list[str],
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
) -> list[dict[str, Any]]:
    validate_table_name(table_name)
    if not keys:
        return []
    out: list[dict[str, Any]] = []
    for key in keys:
        row = get_row(db, table_name, key, version=version)
        if row is not None:
            out.append(row)
    return out


def update_row_payload(
    db: Session,
    table_name: str,
    signal_key: str,
    payload: dict[str, Any],
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
) -> dict[str, Any] | None:
    """Update payload for an existing row. Returns updated row or None if not found."""
    validate_table_name(table_name)
    existing = get_row(db, table_name, signal_key, version=version)
    if existing is None:
        return None
    upsert_rows(
        db,
        table_name,
        [
            {
                "signal_key": signal_key,
                "payload": payload,
                "source_run_id": existing.get("source_run_id"),
            }
        ],
        version=version,
    )
    return get_row(db, table_name, signal_key, version=version)


def create_row(
    db: Session,
    table_name: str,
    signal_key: str,
    payload: dict[str, Any],
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
    source_run_id: str | None = None,
) -> dict[str, Any] | None:
    """Create a new row. Returns created row or None if signal_key already exists."""
    validate_table_name(table_name)
    key = signal_key.strip()
    if not key:
        raise ValueError("signal_key must not be empty")
    if get_row(db, table_name, key, version=version) is not None:
        return None
    upsert_rows(
        db,
        table_name,
        [
            {
                "signal_key": key,
                "payload": payload,
                "source_run_id": source_run_id,
            }
        ],
        version=version,
    )
    return get_row(db, table_name, key, version=version)


def delete_rows(
    db: Session,
    table_name: str,
    keys: list[str],
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
) -> tuple[int, list[str]]:
    """Delete rows by signal_key within a version. Returns (deleted_count, keys_not_found)."""
    validate_table_name(table_name)
    unique_keys = list(dict.fromkeys(keys))
    if not unique_keys:
        return 0, []

    placeholders = ", ".join(f":key_{i}" for i in range(len(unique_keys)))
    params = {f"key_{i}": key for i, key in enumerate(unique_keys)}
    params["version"] = version

    check_sql = f"SELECT signal_key FROM {table_name} WHERE version = :version AND signal_key IN ({placeholders})"
    found = {str(row.signal_key) for row in db.execute(text(check_sql), params).mappings().all()}
    if found:
        delete_sql = f"DELETE FROM {table_name} WHERE version = :version AND signal_key IN ({placeholders})"
        db.execute(text(delete_sql), params)
        db.commit()

    not_found = [key for key in unique_keys if key not in found]
    return len(found), not_found


def delete_version_rows(db: Session, table_name: str, version: str) -> int:
    validate_table_name(table_name)
    sql = f"DELETE FROM {table_name} WHERE version = :version"
    result = db.execute(text(sql), {"version": version})
    db.commit()
    return int(result.rowcount or 0)


def replicate_version(
    db: Session,
    table_name: str,
    *,
    source_version: str,
    target_version: str,
    batch_size: int = REPLICATE_BATCH_SIZE,
) -> int:
    validate_table_name(table_name)
    total = 0
    offset = 0
    while True:
        sql = f"""
INSERT INTO {table_name} (signal_key, version, payload, updated_at, source_run_id)
SELECT signal_key, :target_version, payload, now(), source_run_id
FROM {table_name}
WHERE version = :source_version
ORDER BY signal_key
LIMIT :limit OFFSET :offset
ON CONFLICT (signal_key, version) DO NOTHING
"""
        result = db.execute(
            text(sql),
            {
                "source_version": source_version,
                "target_version": target_version,
                "limit": batch_size,
                "offset": offset,
            },
        )
        inserted = int(result.rowcount or 0)
        total += inserted
        db.commit()
        if inserted < batch_size:
            break
        offset += batch_size
    return total


def upsert_rows(
    db: Session,
    table_name: str,
    rows: list[dict[str, Any]],
    *,
    version: str = DEFAULT_SIGNAL_VERSION,
) -> int:
    validate_table_name(table_name)
    if not rows:
        return 0

    sql = f"""
INSERT INTO {table_name} (signal_key, version, payload, updated_at, source_run_id)
VALUES (:signal_key, :version, CAST(:payload AS jsonb), now(), :source_run_id)
ON CONFLICT (signal_key, version) DO UPDATE SET
  payload = EXCLUDED.payload,
  updated_at = now(),
  source_run_id = EXCLUDED.source_run_id
"""
    for row in rows:
        payload = row["payload"]
        if not isinstance(payload, str):
            payload = json.dumps(payload)
        source_run_id = row.get("source_run_id")
        if source_run_id is not None and not isinstance(source_run_id, UUID):
            source_run_id = str(source_run_id)
        db.execute(
            text(sql),
            {
                "signal_key": row["signal_key"],
                "version": version,
                "payload": payload,
                "source_run_id": source_run_id,
            },
        )
    db.commit()
    return len(rows)
