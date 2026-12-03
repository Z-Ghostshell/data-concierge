"""LLM router client (OpenAI-compatible chat completions)."""

__version__ = "0.1.0"

from data_concierge_app._vendor.llm_router_client.chat import (
    ContentFilteredError,
    build_chat_completion_messages,
    call_llm,
    count_tokens,
    get_openai_client,
)
from data_concierge_app._vendor.llm_router_client.ocr import call_ocr, pages_markdown_to_text

__all__ = [
    "ContentFilteredError",
    "build_chat_completion_messages",
    "call_llm",
    "call_ocr",
    "count_tokens",
    "get_openai_client",
    "pages_markdown_to_text",
]
