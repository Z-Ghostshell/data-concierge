"""Per-run crawl artifact storage on local filesystem."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from data_concierge_app.crawler.models import (
    CrawlManifest,
    ExtractedEntity,
    PageRecord,
    SiteProfile,
)
from data_concierge_app.settings import get_settings


class CrawlStorage:
    """Layout: {root}/{pipeline_id}/{run_id}/{storage_key}/..."""

    def __init__(self, pipeline_id: str, run_id: str, *, storage_key: str = "crawl") -> None:
        settings = get_settings()
        self.storage_key = storage_key
        self.root = Path(settings.ARTIFACT_LOCAL_ROOT) / pipeline_id / run_id / storage_key
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "entities").mkdir(exist_ok=True)
        if storage_key == "crawl":
            (self.root / "pages").mkdir(exist_ok=True)
            (self.root / "assets").mkdir(exist_ok=True)
            (self.root / "sites").mkdir(exist_ok=True)
        if storage_key == "parallel":
            (self.root / "task_runs").mkdir(exist_ok=True)

    @property
    def base_uri(self) -> str:
        return str(self.root)

    def content_hash(self, content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()[:16]

    def write_page(
        self,
        content_hash: str,
        raw_html: bytes,
        cleaned_text: str,
        meta: dict[str, Any],
    ) -> tuple[str, str, str]:
        page_dir = self.root / "pages" / content_hash
        page_dir.mkdir(parents=True, exist_ok=True)
        raw_path = page_dir / "raw.html"
        clean_path = page_dir / "cleaned.txt"
        meta_path = page_dir / "meta.json"
        raw_path.write_bytes(raw_html)
        clean_path.write_text(cleaned_text, encoding="utf-8")
        meta_path.write_text(json.dumps(meta, default=str, indent=2), encoding="utf-8")
        return str(raw_path), str(clean_path), str(meta_path)

    def write_site_profile(self, domain: str, profile: SiteProfile) -> str:
        domain_dir = self.root / "sites" / _safe_dir_name(domain)
        domain_dir.mkdir(parents=True, exist_ok=True)
        path = domain_dir / "site_profile.json"
        path.write_text(profile.model_dump_json(indent=2), encoding="utf-8")
        return str(path)

    def write_entity(self, entity: ExtractedEntity) -> str:
        path = self.root / "entities" / f"{entity.entity_id}.json"
        path.write_text(entity.model_dump_json(indent=2), encoding="utf-8")
        return str(path)

    def append_entities_jsonl(self, entity: ExtractedEntity) -> None:
        jsonl = self.root / "entities.jsonl"
        with open(jsonl, "a", encoding="utf-8") as f:
            f.write(entity.model_dump_json() + "\n")

    def write_asset(self, sha256: str, data: bytes, ext: str) -> str:
        path = self.root / "assets" / f"{sha256}{ext}"
        path.write_bytes(data)
        return str(path)

    def write_manifest(self, manifest: CrawlManifest) -> str:
        path = self.root / "manifest.yaml"
        data = manifest.model_dump(mode="json")
        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, sort_keys=False, default_flow_style=False)
        return str(path)

    def write_task_run(self, url_key: str, data: dict[str, Any]) -> str:
        """Store raw Parallel task run result JSON."""
        path = self.root / "task_runs" / f"{url_key}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, default=str, indent=2), encoding="utf-8")
        return str(path)


def _safe_dir_name(domain: str) -> str:
    return domain.replace(":", "_").replace("/", "_")


def build_manifest(
    *,
    run_id: str,
    pipeline_name: str,
    started_at: datetime,
    crawl_edges: list[str],
    max_depth: int,
    max_pages: int,
    extraction_goal: str,
    entity_type: str,
    pages: list[PageRecord],
    entity_paths: list[str],
    asset_paths: list[str],
    site_profile_paths: list[str],
) -> CrawlManifest:
    domains = sorted({p.final_url.split("/")[2] if "://" in p.final_url else "" for p in pages if p.final_url})
    domains = [d for d in domains if d]
    return CrawlManifest(
        run_id=run_id,
        pipeline_name=pipeline_name,
        started_at=started_at,
        finished_at=datetime.now(UTC),
        crawler_backend="llm",
        crawl_edges=crawl_edges,
        max_depth=max_depth,
        max_pages=max_pages,
        pages_visited=len(pages),
        entities_extracted=len(entity_paths),
        assets_downloaded=len(asset_paths),
        extraction_goal=extraction_goal,
        entity_type=entity_type,
        site_domains=domains,
        pages=pages,
        entity_paths=entity_paths,
        asset_paths=asset_paths,
        site_profile_paths=site_profile_paths,
    )
