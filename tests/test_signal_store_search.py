from __future__ import annotations

import pytest

from data_concierge_app.signal_store.repository import _escape_like_pattern, _payload_search_clause
from data_concierge_app.signal_store.search_fields import resolve_search_fields


def test_escape_like_pattern() -> None:
    assert _escape_like_pattern("100%") == "100\\%"
    assert _escape_like_pattern("a_b") == "a\\_b"


def test_payload_search_clause_valid_field() -> None:
    assert "payload->>'name'" in _payload_search_clause("name")


def test_payload_search_clause_rejects_invalid_field() -> None:
    with pytest.raises(ValueError, match="invalid search field"):
        _payload_search_clause("name;drop")


def test_resolve_search_fields_defaults() -> None:
    fields = resolve_search_fields("weather", None)
    assert "geo_cell" in fields
    assert "forecast_date" in fields


def test_resolve_search_fields_subset() -> None:
    fields = resolve_search_fields("weather", ["geo_cell", "timezone"])
    assert fields == ("geo_cell", "timezone")


def test_resolve_search_fields_rejects_unknown() -> None:
    with pytest.raises(ValueError, match="Unsupported search fields"):
        resolve_search_fields("weather", ["not_a_field"])


def test_resolve_search_fields_unsupported_entity() -> None:
    with pytest.raises(ValueError, match="does not support payload search"):
        resolve_search_fields("unknown_entity", None)
