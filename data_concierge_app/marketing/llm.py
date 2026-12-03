"""Marketing LLM calls via llm-router."""

from __future__ import annotations

import asyncio
import contextvars
from typing import TypeVar

from pydantic import BaseModel

from data_concierge_app.node_env_context import get_active_profile_vars, llm_env_scope
from data_concierge_app.settings import get_settings

T = TypeVar("T", bound=BaseModel)


def call_marketing_llm_structured(
    messages: list[dict[str, str]],
    response_model: type[T],
    *,
    model_id: str | None = None,
    temperature: float = 0.3,
    max_output_tokens: int | None = 16384,
) -> T:
    from data_concierge_app._vendor.llm_router_client import call_llm

    settings = get_settings()
    resolved_model = model_id or settings.MARKETING_LLM_MODEL or settings.CRAWLER_LLM_MODEL
    with llm_env_scope(get_active_profile_vars()):
        result = call_llm(
            model_id=resolved_model,
            messages=messages,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            structured_output=response_model,
        )
    if isinstance(result, response_model):
        return result
    if isinstance(result, BaseModel):
        return response_model.model_validate(result.model_dump())
    if isinstance(result, dict):
        return response_model.model_validate(result)
    raise ValueError(f"unexpected LLM result type: {type(result)}")


async def call_marketing_llm(
    messages: list[dict[str, str]],
    response_model: type[T],
    **kwargs: object,
) -> T:
    ctx = contextvars.copy_context()
    return await asyncio.to_thread(ctx.run, call_marketing_llm_structured, messages, response_model, **kwargs)
