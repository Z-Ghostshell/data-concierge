"""Pydantic models for the LLM site crawler."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class FieldSpec(BaseModel):
    name: str
    type: Literal["string", "number", "boolean", "url", "array", "object"] = "string"
    required: bool = False
    hint: str | None = None


class ExtractionSpec(BaseModel):
    goal: str
    entity_type: str = "entity"
    fields: list[FieldSpec] = Field(default_factory=list)
    examples: list[dict[str, Any]] = Field(default_factory=list)

    def validate_payload(self, payload: dict[str, Any]) -> list[str]:
        """Return validation error messages; empty if valid."""
        errors: list[str] = []
        for field in self.fields:
            if field.required and field.name not in payload:
                errors.append(f"missing required field: {field.name}")
                continue
            if field.name not in payload:
                continue
            val = payload[field.name]
            if field.type == "number" and not isinstance(val, int | float):
                errors.append(f"{field.name}: expected number")
            elif field.type == "boolean" and not isinstance(val, bool):
                errors.append(f"{field.name}: expected boolean")
            elif field.type == "url" and not isinstance(val, str):
                errors.append(f"{field.name}: expected url string")
        return errors


class PageTypeSpec(BaseModel):
    name: str
    url_patterns: list[str] = Field(default_factory=list)
    content_role: str = ""
    is_extraction_target: bool = False
    field_hints: dict[str, str] = Field(default_factory=dict)


class SiteProfile(BaseModel):
    domain: str
    page_types: list[PageTypeSpec] = Field(default_factory=list)
    navigation_hints: str = ""
    link_selection_rules: str = ""
    target_page_types: list[str] = Field(default_factory=list)

    def classify_url(self, url: str) -> str | None:
        for pt in self.page_types:
            for pattern in pt.url_patterns:
                if pattern in url or _url_matches_simple(url, pattern):
                    return pt.name
        return None

    def is_target_page_type(self, page_type: str | None) -> bool:
        if not page_type:
            return False
        if self.target_page_types:
            return page_type in self.target_page_types
        return any(pt.name == page_type and pt.is_extraction_target for pt in self.page_types)


def _url_matches_simple(url: str, pattern: str) -> bool:
    """Match glob-like patterns: * as wildcard segment."""
    if "*" not in pattern:
        return pattern in url
    parts = pattern.split("*")
    pos = 0
    for i, part in enumerate(parts):
        if not part:
            continue
        idx = url.find(part, pos)
        if idx < 0:
            return False
        if i == 0 and not pattern.startswith("*") and idx != 0:
            return False
        pos = idx + len(part)
    if parts[-1] and not pattern.endswith("*") and pos != len(url):
        return url.endswith(parts[-1]) or parts[-1] in url[pos:]
    return True


class PageRecord(BaseModel):
    url: str
    final_url: str
    status: int
    content_hash: str
    page_type: str | None = None
    depth: int = 0
    raw_html_path: str | None = None
    cleaned_text_path: str | None = None
    meta_path: str | None = None


class ExtractedEntity(BaseModel):
    entity_id: str = Field(default_factory=lambda: str(uuid4()))
    entity_type: str
    payload: dict[str, Any]
    source_url: str
    page_type: str | None = None
    confidence: float = 0.0
    extracted_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("extracted_at", mode="before")
    @classmethod
    def _parse_extracted_at(cls, v: object) -> datetime:
        if isinstance(v, datetime):
            return v
        if isinstance(v, str):
            return datetime.fromisoformat(v.replace("Z", "+00:00"))
        return datetime.now(UTC)


class AssetRef(BaseModel):
    asset_id: str = Field(default_factory=lambda: str(uuid4()))
    source_url: str
    storage_uri: str
    mime: str = "application/octet-stream"
    sha256: str = ""
    entity_id: str | None = None
    field_name: str | None = None


class ParallelTaskRecord(BaseModel):
    seed_url: str
    parallel_run_id: str
    status: str
    processor: str
    result_path: str
    output_type: str = "text"


class CrawlManifest(BaseModel):
    run_id: str
    pipeline_name: str
    started_at: datetime
    finished_at: datetime | None = None
    crawler_backend: str = "llm"
    crawl_edges: list[str] = Field(default_factory=list)
    max_depth: int = 2
    max_pages: int = 30
    pages_visited: int = 0
    entities_extracted: int = 0
    assets_downloaded: int = 0
    extraction_goal: str = ""
    entity_type: str = "entity"
    parallel_processor: str | None = None
    site_domains: list[str] = Field(default_factory=list)
    pages: list[PageRecord] = Field(default_factory=list)
    entity_paths: list[str] = Field(default_factory=list)
    asset_paths: list[str] = Field(default_factory=list)
    site_profile_paths: list[str] = Field(default_factory=list)
    parallel_tasks: list[ParallelTaskRecord] = Field(default_factory=list)


# LLM structured output wrappers


class SiteProfileLLMOut(BaseModel):
    """LLM response for site structure learning."""

    domain: str
    page_types: list[PageTypeSpec]
    navigation_hints: str = ""
    link_selection_rules: str = ""
    target_page_types: list[str] = Field(default_factory=list)


class EntityExtractionLLMOut(BaseModel):
    entities: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float = 0.0


class LinkDiscoveryLLMOut(BaseModel):
    urls: list[str] = Field(default_factory=list)
    reasoning: str = ""
