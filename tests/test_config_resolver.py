from __future__ import annotations

from unittest.mock import patch

from data_concierge_app.config_resolver import get_effective_settings, mask_secret


def test_mask_secret() -> None:
    assert mask_secret("sk-abcdefghijklmnop") == "••••••••mnop"
    assert mask_secret("") is None


def test_get_effective_settings_uses_profile_vars() -> None:
    with patch(
        "data_concierge_app.config_resolver.get_active_profile_vars",
        return_value={"PARALLEL_API_KEY": "from-profile"},
    ):
        settings = get_effective_settings()
    assert settings.PARALLEL_API_KEY == "from-profile"
