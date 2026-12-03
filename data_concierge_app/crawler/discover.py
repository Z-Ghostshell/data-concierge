"""Link discovery and ranking for guided crawl."""

from __future__ import annotations

from data_concierge_app.crawler.html_clean import extract_links
from data_concierge_app.crawler.llm import call_llm_structured_async
from data_concierge_app.crawler.models import ExtractionSpec, LinkDiscoveryLLMOut, SiteProfile

MAX_CANDIDATES = 50
MAX_LINKS_PER_PAGE = 15


async def discover_links(
    html: str,
    page_url: str,
    profile: SiteProfile,
    spec: ExtractionSpec,
    *,
    same_domain_only: bool = True,
) -> list[str]:
    candidates = extract_links(html, page_url, same_domain_only=same_domain_only)
    if not candidates:
        return []
    if len(candidates) <= MAX_LINKS_PER_PAGE:
        return candidates[:MAX_LINKS_PER_PAGE]

    capped = candidates[:MAX_CANDIDATES]
    messages = [
        {
            "role": "system",
            "content": (
                "Select URLs to crawl next for data extraction. "
                "Prefer pages likely to contain target entities. Return only URLs from the candidate list."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Extraction goal: {spec.goal}\n"
                f"Entity type: {spec.entity_type}\n"
                f"Site link rules: {profile.link_selection_rules}\n"
                f"Navigation hints: {profile.navigation_hints}\n"
                f"Target page types: {', '.join(profile.target_page_types)}\n"
                f"Current page: {page_url}\n\n"
                f"Candidates:\n" + "\n".join(capped) + f"\n\nPick up to {MAX_LINKS_PER_PAGE} URLs."
            ),
        },
    ]
    out = await call_llm_structured_async(messages, LinkDiscoveryLLMOut)
    valid = [u for u in out.urls if u in capped]
    if valid:
        return valid[:MAX_LINKS_PER_PAGE]
    return capped[:MAX_LINKS_PER_PAGE]
