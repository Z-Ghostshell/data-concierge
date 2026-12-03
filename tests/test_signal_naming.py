from __future__ import annotations

import pytest

from data_concierge_app.signal_store.ddl import validate_table_name
from data_concierge_app.signal_store.naming import table_name_for_slug, validate_slug


def test_validate_slug_ok() -> None:
    assert validate_slug("sample_entity") == "sample_entity"


def test_validate_slug_rejects_uppercase() -> None:
    with pytest.raises(ValueError):
        validate_slug("Sample_Property")


def test_table_name_for_slug() -> None:
    assert table_name_for_slug("sample_entity") == "sig_sample_entity"
    validate_table_name("sig_sample_entity")
