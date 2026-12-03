"""Allowlisted keys for node_env profiles.

When adding integration credentials for a new node, extend this module and the
Node Environments UI.
"""

from __future__ import annotations

CONFIG_KEYS: tuple[str, ...] = (
    "LLM_ROUTER_BASE_URL",
    "LLM_ROUTER_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_API_KEY",
    "OPENMETEO_BASE_URL",
    "OPENSKY_USERNAME",
    "OPENSKY_PASSWORD",
    "OPENSKY_BASE_URL",
    "PARALLEL_API_KEY",
    "PARALLEL_PROCESSOR",
    "PARALLEL_API_TIMEOUT_SECONDS",
    "PARALLEL_MAX_PARALLEL",
)

SECRET_KEYS: frozenset[str] = frozenset(
    {
        "LLM_ROUTER_API_KEY",
        "OPENAI_API_KEY",
        "OPENSKY_PASSWORD",
        "PARALLEL_API_KEY",
    }
)

CONFIG_KEY_GROUPS: dict[str, list[str]] = {
    "llm": ["LLM_ROUTER_BASE_URL", "LLM_ROUTER_API_KEY"],
    "llm_legacy": ["OPENAI_BASE_URL", "OPENAI_API_KEY"],
    "openmeteo": [
        "OPENMETEO_BASE_URL",
    ],
    "opensky": [
        "OPENSKY_USERNAME",
        "OPENSKY_PASSWORD",
        "OPENSKY_BASE_URL",
    ],
    "parallel": [
        "PARALLEL_API_KEY",
        "PARALLEL_PROCESSOR",
        "PARALLEL_API_TIMEOUT_SECONDS",
        "PARALLEL_MAX_PARALLEL",
    ],
}
