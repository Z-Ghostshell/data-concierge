"""Async HTTP fetch for ICS calendar feeds."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 60.0
USER_AGENT = "data-concierge-civic-ics/1.0"


@dataclass(frozen=True)
class IcsFetchResult:
    feed_id: str
    url: str
    content: bytes | None
    status_code: int | None
    error: str | None
    headers: dict[str, str]


async def fetch_ics_feed(
    url: str,
    *,
    feed_id: str,
    client: httpx.AsyncClient | None = None,
) -> IcsFetchResult:
    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient(
            timeout=DEFAULT_TIMEOUT_SECONDS,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept": "text/calendar, application/ics, */*"},
        )
    try:
        response = await client.get(url)
        headers = {k.lower(): v for k, v in response.headers.items()}
        if response.status_code >= 400:
            return IcsFetchResult(
                feed_id=feed_id,
                url=url,
                content=None,
                status_code=response.status_code,
                error=f"HTTP {response.status_code}",
                headers=headers,
            )
        content = response.content
        if not content.strip():
            return IcsFetchResult(
                feed_id=feed_id,
                url=url,
                content=None,
                status_code=response.status_code,
                error="empty response",
                headers=headers,
            )
        return IcsFetchResult(
            feed_id=feed_id,
            url=url,
            content=content,
            status_code=response.status_code,
            error=None,
            headers=headers,
        )
    except httpx.HTTPError as exc:
        logger.debug("ICS fetch failed feed_id=%s url=%s: %s", feed_id, url, exc)
        return IcsFetchResult(
            feed_id=feed_id,
            url=url,
            content=None,
            status_code=None,
            error=str(exc),
            headers={},
        )
    finally:
        if owns_client and client is not None:
            await client.aclose()


def fetch_result_to_raw_event(result: IcsFetchResult, *, query_meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "feed_id": result.feed_id,
        "feed_url": result.url,
        "fetch_status_code": result.status_code,
        "fetch_error": result.error,
        "fetch_headers": result.headers,
        "content_base64": None,
        "content_size": len(result.content) if result.content else 0,
        **query_meta,
        "_ics_bytes": result.content,
    }
