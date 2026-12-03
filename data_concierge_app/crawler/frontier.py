"""URL frontier with deduplication and crawl budgets."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass
class FrontierItem:
    url: str
    depth: int


class CrawlFrontier:
    def __init__(self, max_depth: int, max_pages: int) -> None:
        self.max_depth = max_depth
        self.max_pages = max_pages
        self._queue: deque[FrontierItem] = deque()
        self._seen: set[str] = set()
        self.pages_fetched = 0

    def seed(self, urls: list[str]) -> None:
        for url in urls:
            self.enqueue(url, depth=0)

    def enqueue(self, url: str, depth: int) -> bool:
        normalized = url.split("#")[0].rstrip("/")
        if normalized in self._seen:
            return False
        if depth > self.max_depth:
            return False
        if self.pages_fetched + len(self._queue) >= self.max_pages:
            return False
        self._seen.add(normalized)
        self._queue.append(FrontierItem(url=normalized, depth=depth))
        return True

    def pop(self) -> FrontierItem | None:
        if not self._queue:
            return None
        return self._queue.popleft()

    def mark_fetched(self) -> None:
        self.pages_fetched += 1

    def mark_seen(self, url: str) -> None:
        """Mark URL as visited without enqueueing (e.g. after seed fetch in learn phase)."""
        self._seen.add(url.split("#")[0].rstrip("/"))

    def has_pending(self) -> bool:
        return bool(self._queue) and self.pages_fetched < self.max_pages

    def can_fetch_more(self) -> bool:
        return self.pages_fetched < self.max_pages


def registrable_domain(url: str) -> str:
    parsed = urlparse(url)
    return parsed.netloc.lower()
