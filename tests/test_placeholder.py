"""Placeholder tests until data-concierge has real coverage."""

from __future__ import annotations

from data_concierge_app import __version__


def test_package_has_version() -> None:
    assert isinstance(__version__, str)
    assert __version__
