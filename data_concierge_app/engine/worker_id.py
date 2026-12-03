"""Stable worker identity for run ownership and reconcile."""

from __future__ import annotations

import os
import socket

from data_concierge_app.settings import get_settings


def get_worker_id() -> str:
    settings = get_settings()
    if settings.WORKER_ID.strip():
        return settings.WORKER_ID.strip()
    return os.environ.get("HOSTNAME") or socket.gethostname()
