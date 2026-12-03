"""Pipeline group labels (multi-valued metadata on Pipeline rows)."""

from __future__ import annotations

from sqlalchemy.orm import Query, Session

from data_concierge_app.database.models.pipeline import Pipeline

UNGROUPED_SENTINEL = "__ungrouped__"


def normalize_groups(groups: list[str]) -> list[str]:
    """Strip, drop empties, dedupe preserving first-seen order."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in groups:
        name = raw.strip()
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(name)
    return out


def pipeline_groups_from_db(raw: list[str] | None) -> list[str]:
    if not raw:
        return []
    return normalize_groups(raw)


def apply_group_filter(query: Query, group: str | None) -> Query:
    if group is None:
        return query
    if group == UNGROUPED_SENTINEL:
        return query.filter(Pipeline.groups == [])
    return query.filter(Pipeline.groups.contains([group]))


def list_distinct_groups(db: Session) -> list[str]:
    names: set[str] = set()
    for row in db.query(Pipeline.groups).all():
        for g in pipeline_groups_from_db(row[0]):
            names.add(g)
    return sorted(names)
