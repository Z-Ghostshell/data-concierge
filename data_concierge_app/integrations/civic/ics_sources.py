"""Load civic ICS feed registry YAML."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import yaml

from data_concierge_app.config_paths import resolve_config_path

_SLUG_RE = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class IcsFeedQuery:
    city: str
    state: str
    geo_cell: str
    feed_id: str
    url: str
    category: str
    label: str | None = None


def _slug_part(value: str) -> str:
    slug = _SLUG_RE.sub("-", value.lower().strip())
    return slug.strip("-")


def geo_cell_for_city(city: str, state: str) -> str:
    return f"civic:{_slug_part(city)}-{_slug_part(state)}"


def load_civic_event_sources(path: str) -> list[IcsFeedQuery]:
    config_path = resolve_config_path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"civic event sources config not found: {config_path}")
    with config_path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    if not isinstance(raw, dict):
        raise ValueError(f"civic event sources config must be a mapping: {config_path}")
    cities = raw.get("cities")
    if not isinstance(cities, list):
        raise ValueError(f"civic event sources config requires 'cities' list: {config_path}")

    queries: list[IcsFeedQuery] = []
    for i, entry in enumerate(cities):
        if not isinstance(entry, dict):
            raise ValueError(f"cities[{i}] must be a mapping")
        city = str(entry.get("city", "")).strip()
        state = str(entry.get("state", "")).strip()
        if not city or not state:
            raise ValueError(f"cities[{i}] missing city/state")
        feeds = entry.get("feeds")
        if not isinstance(feeds, list) or not feeds:
            raise ValueError(f"cities[{i}] ({city}, {state}) requires non-empty feeds list")
        geo_cell = geo_cell_for_city(city, state)
        for j, feed in enumerate(feeds):
            if not isinstance(feed, dict):
                raise ValueError(f"cities[{i}].feeds[{j}] must be a mapping")
            feed_id = str(feed.get("id", "")).strip()
            url = str(feed.get("url", "")).strip()
            category = str(feed.get("category", "cvb")).strip() or "cvb"
            if not feed_id or not url:
                raise ValueError(f"cities[{i}].feeds[{j}] missing id/url")
            label = feed.get("label")
            label_str = str(label).strip() if label is not None else None
            queries.append(
                IcsFeedQuery(
                    city=city,
                    state=state,
                    geo_cell=geo_cell,
                    feed_id=feed_id,
                    url=url,
                    category=category,
                    label=label_str or None,
                )
            )
    return queries


def slice_feed_queries(
    queries: list[IcsFeedQuery],
    *,
    offset: int = 0,
    limit: int | None = None,
) -> list[IcsFeedQuery]:
    sliced = queries[offset:]
    if limit is not None and limit >= 0:
        sliced = sliced[:limit]
    return sliced


def resolve_feed_limit(limit_raw: Any) -> int | None:
    if limit_raw is None or limit_raw == "":
        return None
    try:
        limit = int(limit_raw)
    except (TypeError, ValueError):
        return None
    if limit < 0:
        return None
    return limit


def resolve_feed_offset(offset_raw: Any) -> int:
    if offset_raw is None or offset_raw == "":
        return 0
    try:
        return max(0, int(offset_raw))
    except (TypeError, ValueError):
        return 0
