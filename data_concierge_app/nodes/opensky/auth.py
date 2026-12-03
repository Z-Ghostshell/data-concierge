"""OpenSky Network API authentication."""

from __future__ import annotations

from data_concierge_app.settings import Settings


def opensky_basic_auth(settings: Settings) -> tuple[str, str]:
    username = (settings.OPENSKY_USERNAME or "").strip()
    password = (settings.OPENSKY_PASSWORD or "").strip()
    if not username or not password:
        raise ValueError("OPENSKY_USERNAME and OPENSKY_PASSWORD must be configured")
    return username, password
