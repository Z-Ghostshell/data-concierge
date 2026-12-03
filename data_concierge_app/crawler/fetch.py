"""Async HTTP fetch for crawler pages and assets."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": "DataConcierge-Crawler/1.0 (research crawler)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: int
    content: bytes
    content_type: str


class CrawlFetcher:
    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self.timeout = timeout or settings.CRAWLER_REQUEST_TIMEOUT_SECONDS
        self._robots: dict[str, RobotFileParser] = {}

    async def fetch(self, url: str) -> FetchResult:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=self.timeout,
            headers=DEFAULT_HEADERS,
        ) as client:
            resp = await client.get(url)
            content_type = resp.headers.get("content-type", "").split(";")[0].strip()
            return FetchResult(
                url=url,
                final_url=str(resp.url),
                status=resp.status_code,
                content=resp.content,
                content_type=content_type,
            )

    async def fetch_bytes(self, url: str) -> tuple[bytes, str]:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=self.timeout,
            headers=DEFAULT_HEADERS,
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "application/octet-stream").split(";")[0].strip()
            return resp.content, content_type

    async def allowed_by_robots(self, url: str) -> bool:
        settings = get_settings()
        if not settings.CRAWLER_RESPECT_ROBOTS:
            return True
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots:
            rp = RobotFileParser()
            robots_url = f"{origin}/robots.txt"
            try:
                async with httpx.AsyncClient(timeout=10.0, headers=DEFAULT_HEADERS) as client:
                    resp = await client.get(robots_url)
                    if resp.status_code == 200:
                        rp.parse(resp.text.splitlines())
                    else:
                        rp.parse([])
            except Exception as e:
                logger.debug("robots.txt fetch failed for %s: %s", origin, e)
                rp.parse([])
            self._robots[origin] = rp
        rp = self._robots[origin]
        return rp.can_fetch(DEFAULT_HEADERS["User-Agent"], url)
