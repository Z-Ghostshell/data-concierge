"""LLM site profile learning from seed pages."""

from __future__ import annotations

from data_concierge_app.crawler.llm import call_llm_structured_async
from data_concierge_app.crawler.models import ExtractionSpec, SiteProfile, SiteProfileLLMOut


def _build_learn_messages(
    domain: str,
    samples: list[tuple[str, str]],
    spec: ExtractionSpec,
) -> list[dict[str, str]]:
    field_desc = ""
    if spec.fields:
        field_desc = "\nTarget fields:\n" + "\n".join(f"- {f.name} ({f.type})" + (f": {f.hint}" if f.hint else "") for f in spec.fields)
    pages_block = ""
    for url, text in samples:
        pages_block += f"\n\n--- PAGE: {url} ---\n{text[:12000]}"
    system = (
        "You analyze website HTML structure (as cleaned text) and produce a site profile "
        "for guided crawling and data extraction. Identify page types, URL patterns, "
        "which page types hold extractable entities, and rules for following relevant links."
    )
    user = (
        f"Domain: {domain}\n"
        f"Extraction goal: {spec.goal}\n"
        f"Entity type: {spec.entity_type}\n"
        f"{field_desc}\n"
        f"Seed pages:{pages_block}\n\n"
        "Return page_types with url_patterns (substring or * wildcard), "
        "mark is_extraction_target on types that contain the entities to extract, "
        "and target_page_types listing names to extract from."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


async def learn_site_profile(
    domain: str,
    samples: list[tuple[str, str]],
    spec: ExtractionSpec,
) -> SiteProfile:
    if not samples:
        raise ValueError("need at least one seed page sample to learn site profile")
    messages = _build_learn_messages(domain, samples, spec)
    out = await call_llm_structured_async(messages, SiteProfileLLMOut)
    profile = SiteProfile(
        domain=out.domain or domain,
        page_types=out.page_types,
        navigation_hints=out.navigation_hints,
        link_selection_rules=out.link_selection_rules,
        target_page_types=out.target_page_types,
    )
    if not profile.target_page_types:
        profile.target_page_types = [pt.name for pt in profile.page_types if pt.is_extraction_target]
    return profile
