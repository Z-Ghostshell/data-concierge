"""Resolve integration settings with node_env profile overlay."""

from __future__ import annotations

import os

from data_concierge_app._vendor.env_context import get_active_vars as get_active_profile_vars
from data_concierge_app.config_keys import CONFIG_KEYS
from data_concierge_app.settings import Settings, get_settings


def mask_secret(value: str | None) -> str | None:
    if not value:
        return None
    trimmed = value.strip()
    if len(trimmed) <= 4:
        return "••••"
    return f"{'•' * 8}{trimmed[-4:]}"


def _resolve_raw(key: str) -> str:
    profile_vars = get_active_profile_vars()
    if profile_vars and key in profile_vars:
        val = profile_vars[key].strip()
        if val:
            return val

    env_val = (os.getenv(key) or "").strip()
    if env_val:
        return env_val

    if key == "LLM_ROUTER_BASE_URL":
        return (os.getenv("LLM_ROUTER_BASE_URL") or "").strip()
    if key == "LLM_ROUTER_API_KEY":
        return (os.getenv("LLM_ROUTER_API_KEY") or "").strip()
    if key == "OPENAI_BASE_URL":
        router_value = (os.getenv("LLM_ROUTER_BASE_URL") or "").strip()
        return router_value or (os.getenv("OPENAI_BASE_URL") or "").strip()
    if key == "OPENAI_API_KEY":
        router_value = (os.getenv("LLM_ROUTER_API_KEY") or "").strip()
        return router_value or (os.getenv("OPENAI_API_KEY") or "").strip()

    settings = get_settings()
    return str(getattr(settings, key, "") or "").strip()


def _coerce_setting_value(key: str, raw: str, base: Settings) -> object:
    if not raw:
        return getattr(base, key)
    if key == "PARALLEL_MAX_PARALLEL":
        return int(raw)
    if key == "PARALLEL_API_TIMEOUT_SECONDS":
        return float(raw)
    return raw


def resolve_int(key: str) -> int:
    return int(_coerce_setting_value(key, _resolve_raw(key), get_settings()))


def resolve_float(key: str) -> float:
    return float(_coerce_setting_value(key, _resolve_raw(key), get_settings()))


def get_effective_settings() -> Settings:
    base = get_settings()
    if not get_active_profile_vars():
        return base

    data = base.model_dump()
    for key in CONFIG_KEYS:
        if not hasattr(base, key):
            continue
        raw = _resolve_raw(key)
        data[key] = _coerce_setting_value(key, raw, base)
    return Settings(**data)


def invalidate_caches() -> None:
    get_settings.cache_clear()
