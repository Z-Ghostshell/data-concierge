from __future__ import annotations

import os

import pytest
from pydantic import BaseModel

from data_concierge_app.crawler.llm import call_llm_structured_async
from data_concierge_app.crud import node_env as node_env_crud
from data_concierge_app.node_env_context import get_active_profile_vars, node_env_scope


class _DummyOut(BaseModel):
    ok: bool = True


@pytest.mark.asyncio
async def test_call_llm_structured_async_applies_profile_in_thread(db, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_ROUTER_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_ROUTER_API_KEY", raising=False)

    profile = node_env_crud.create(db, name="llm-thread-test")
    node_env_crud.bulk_upsert_variables(
        db,
        profile.id,
        [
            ("LLM_ROUTER_BASE_URL", "https://router-from-profile.example"),
            ("LLM_ROUTER_API_KEY", "profile-key"),
        ],
    )

    seen: dict[str, str] = {}

    def fake_call_llm(**_kwargs: object) -> _DummyOut:
        seen["base"] = os.environ.get("LLM_ROUTER_BASE_URL", "")
        seen["key"] = os.environ.get("LLM_ROUTER_API_KEY", "")
        return _DummyOut()

    monkeypatch.setattr("data_concierge_app._vendor.llm_router_client.call_llm", fake_call_llm)

    with node_env_scope("llm-thread-test", db):
        assert get_active_profile_vars() is not None
        await call_llm_structured_async([{"role": "user", "content": "hi"}], _DummyOut)

    assert seen["base"] == "https://router-from-profile.example"
    assert seen["key"] == "profile-key"
