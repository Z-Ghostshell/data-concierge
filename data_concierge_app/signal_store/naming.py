"""Slug and physical table naming for signal entities."""

from __future__ import annotations

import re

SLUG_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
WRITABLE_ENTITY_TYPES = frozenset({"document"})


def validate_slug(slug: str) -> str:
    s = slug.strip()
    if not SLUG_PATTERN.match(s):
        raise ValueError("slug must match ^[a-z][a-z0-9_]{0,62}$ (lowercase letter first, then letters, digits, underscores)")
    return s


def table_name_for_slug(slug: str) -> str:
    return f"sig_{validate_slug(slug)}"
