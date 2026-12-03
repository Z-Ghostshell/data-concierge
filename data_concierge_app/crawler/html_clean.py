"""HTML cleaning and link extraction."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

_SKIP_EXTENSIONS = (
    ".pdf",
    ".zip",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".css",
    ".js",
    ".ico",
    ".mp4",
    ".mp3",
)


def html_to_clean_text(html: str, max_chars: int = 80_000) -> str:
    """Strip boilerplate and return readable text for LLM prompts."""
    try:
        import trafilatura

        extracted = trafilatura.extract(html, include_comments=False, include_tables=True)
        if extracted and len(extracted.strip()) > 100:
            text = extracted.strip()
            return text[:max_chars] if len(text) > max_chars else text
    except Exception:
        pass

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()
    text = soup.get_text(separator="\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()[:max_chars]


def extract_links(html: str, base_url: str, same_domain_only: bool = True) -> list[str]:
    """Extract absolute HTTP(S) links from HTML."""
    soup = BeautifulSoup(html, "html.parser")
    base_domain = urlparse(base_url).netloc
    seen: set[str] = set()
    out: list[str] = []

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            continue
        path_lower = (parsed.path or "").lower()
        if any(path_lower.endswith(ext) for ext in _SKIP_EXTENSIONS):
            continue
        if same_domain_only and parsed.netloc != base_domain:
            continue
        normalized = absolute.split("#")[0].rstrip("/")
        if normalized not in seen:
            seen.add(normalized)
            out.append(normalized)
    return out
