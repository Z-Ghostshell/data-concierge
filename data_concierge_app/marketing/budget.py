"""Token budget estimator for RSS collection."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    return len(text) // CHARS_PER_TOKEN


class TokenBudget:
    def __init__(self, max_tokens: int):
        self.max_tokens = max_tokens
        self.used = 0

    @property
    def remaining(self) -> int:
        return max(0, self.max_tokens - self.used)

    def consume(self, tokens: int) -> None:
        self.used += tokens
        if self.used > self.max_tokens:
            logger.warning("Token budget exceeded: %d / %d", self.used, self.max_tokens)

    def fits(self, tokens: int) -> bool:
        return tokens <= self.remaining

    def __repr__(self) -> str:
        return f"TokenBudget(used={self.used}, remaining={self.remaining}, max={self.max_tokens})"
