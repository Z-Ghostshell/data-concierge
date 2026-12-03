"""LLM entity extraction from page content."""

from __future__ import annotations

import logging

from data_concierge_app.crawler.llm import call_llm_structured_async
from data_concierge_app.crawler.models import EntityExtractionLLMOut, ExtractedEntity, ExtractionSpec, SiteProfile

logger = logging.getLogger(__name__)


def _build_extract_messages(
    url: str,
    cleaned_text: str,
    page_type: str | None,
    profile: SiteProfile,
    spec: ExtractionSpec,
) -> list[dict[str, str]]:
    field_desc = ""
    if spec.fields:
        field_desc = "Required output fields:\n" + "\n".join(
            f"- {f.name} ({f.type}, required={f.required})" + (f": {f.hint}" if f.hint else "") for f in spec.fields
        )
    hints = ""
    if page_type:
        for pt in profile.page_types:
            if pt.name == page_type and pt.field_hints:
                hints = "Field hints: " + str(pt.field_hints)
    system = "Extract structured entities from web page content. Return zero or more entities as JSON. Only include facts present on the page."
    user = (
        f"URL: {url}\n"
        f"Page type: {page_type or 'unknown'}\n"
        f"Goal: {spec.goal}\n"
        f"Entity type: {spec.entity_type}\n"
        f"{field_desc}\n"
        f"{hints}\n"
        f"Site navigation context: {profile.navigation_hints[:2000]}\n\n"
        f"Page content:\n{cleaned_text[:24000]}"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


async def extract_entities_from_page(
    url: str,
    cleaned_text: str,
    page_type: str | None,
    profile: SiteProfile,
    spec: ExtractionSpec,
) -> list[ExtractedEntity]:
    if not cleaned_text.strip():
        return []
    messages = _build_extract_messages(url, cleaned_text, page_type, profile, spec)
    out = await call_llm_structured_async(messages, EntityExtractionLLMOut)
    entities: list[ExtractedEntity] = []
    for raw in out.entities:
        if not isinstance(raw, dict):
            continue
        payload = {k: v for k, v in raw.items() if k not in ("confidence",)}
        errors = spec.validate_payload(payload)
        if errors:
            logger.warning("entity validation warnings for %s: %s", url, errors)
        entities.append(
            ExtractedEntity(
                entity_type=spec.entity_type,
                payload=payload,
                source_url=url,
                page_type=page_type,
                confidence=out.confidence,
            )
        )
    return entities
