"""Per-entity allowlists for signal row payload search."""

from __future__ import annotations

ENTITY_SEARCH_FIELDS: dict[str, tuple[str, ...]] = {
    "weather": (
        "geo_cell",
        "forecast_date",
        "timezone",
    ),
    "civic_event": (
        "title",
        "location",
        "source_id",
    ),
    "sample_entity": (
        "name",
        "input_city",
    ),
}


def default_search_fields(slug: str) -> tuple[str, ...]:
    return ENTITY_SEARCH_FIELDS.get(slug, ())


def resolve_search_fields(slug: str, fields: list[str] | None) -> tuple[str, ...]:
    allowed = set(ENTITY_SEARCH_FIELDS.get(slug, ()))
    if not allowed:
        raise ValueError(f"Signal entity {slug!r} does not support payload search")

    if not fields:
        return ENTITY_SEARCH_FIELDS[slug]

    unknown = [f for f in fields if f not in allowed]
    if unknown:
        raise ValueError(f"Unsupported search fields for {slug!r}: {', '.join(unknown)}")

    return tuple(fields)
