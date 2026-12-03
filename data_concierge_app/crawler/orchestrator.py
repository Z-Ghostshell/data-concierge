"""Guided crawl orchestration."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from data_concierge_app.crawler.assets import download_entity_assets
from data_concierge_app.crawler.discover import discover_links
from data_concierge_app.crawler.extract import extract_entities_from_page
from data_concierge_app.crawler.fetch import CrawlFetcher
from data_concierge_app.crawler.frontier import CrawlFrontier, registrable_domain
from data_concierge_app.crawler.html_clean import html_to_clean_text
from data_concierge_app.crawler.learn import learn_site_profile
from data_concierge_app.crawler.models import AssetRef, ExtractedEntity, PageRecord, SiteProfile
from data_concierge_app.crawler.spec import load_extraction_spec
from data_concierge_app.crawler.storage import CrawlStorage, build_manifest
from data_concierge_app.settings import get_settings

logger = logging.getLogger(__name__)

SEED_SAMPLES_PER_DOMAIN = 3


async def run_guided_crawl(
    *,
    pipeline_id: str,
    run_id: str,
    pipeline_name: str,
    crawl_edges: list[str],
    extraction_spec_path: str,
    max_depth: int | None = None,
    max_pages: int | None = None,
    same_domain_only: bool = True,
) -> dict[str, Any]:
    settings = get_settings()
    max_depth = max_depth if max_depth is not None else settings.CRAWLER_MAX_DEPTH_DEFAULT
    max_pages = max_pages if max_pages is not None else settings.CRAWLER_MAX_PAGES_DEFAULT

    spec = load_extraction_spec(extraction_spec_path)
    storage = CrawlStorage(pipeline_id, run_id)
    fetcher = CrawlFetcher()
    frontier = CrawlFrontier(max_depth=max_depth, max_pages=max_pages)
    frontier.seed(crawl_edges)

    started_at = datetime.now(UTC)
    pages: list[PageRecord] = []
    entity_paths: list[str] = []
    asset_paths: list[str] = []
    site_profile_paths: list[str] = []
    all_entities: list[ExtractedEntity] = []
    profiles_by_domain: dict[str, SiteProfile] = {}

    # Phase 1: learn site profiles from seeds (grouped by domain)
    seeds_by_domain: dict[str, list[str]] = {}
    for url in crawl_edges:
        domain = registrable_domain(url)
        seeds_by_domain.setdefault(domain, []).append(url)

    for domain, seed_urls in seeds_by_domain.items():
        samples: list[tuple[str, str]] = []
        for url in seed_urls[:SEED_SAMPLES_PER_DOMAIN]:
            if not await fetcher.allowed_by_robots(url):
                logger.info("robots disallow seed %s", url)
                continue
            try:
                result = await fetcher.fetch(url)
            except Exception as e:
                logger.warning("seed fetch failed %s: %s", url, e)
                continue
            if result.status != 200 or "html" not in result.content_type.lower():
                continue
            html = result.content.decode("utf-8", errors="replace")
            cleaned = html_to_clean_text(html)
            samples.append((result.final_url, cleaned))
            frontier.mark_seen(url)
        if samples:
            profile = await learn_site_profile(domain, samples, spec)
            profiles_by_domain[domain] = profile
            site_profile_paths.append(storage.write_site_profile(domain, profile))

    # Phase 2: guided crawl loop
    while frontier.has_pending() and frontier.can_fetch_more():
        item = frontier.pop()
        if item is None:
            break
        domain = registrable_domain(item.url)
        profile = profiles_by_domain.get(domain)
        if profile is None and domain in seeds_by_domain:
            profile = SiteProfile(domain=domain, target_page_types=[])
            profiles_by_domain[domain] = profile

        if not await fetcher.allowed_by_robots(item.url):
            logger.info("robots disallow %s", item.url)
            continue

        try:
            result = await fetcher.fetch(item.url)
        except Exception as e:
            logger.warning("fetch failed %s: %s", item.url, e)
            continue

        frontier.mark_fetched()
        if result.status != 200:
            continue

        html = result.content.decode("utf-8", errors="replace")
        content_hash = storage.content_hash(result.content)
        cleaned = html_to_clean_text(html)
        page_type = profile.classify_url(result.final_url) if profile else None

        raw_path, clean_path, meta_path = storage.write_page(
            content_hash,
            result.content,
            cleaned,
            {
                "url": item.url,
                "final_url": result.final_url,
                "status": result.status,
                "depth": item.depth,
                "page_type": page_type,
            },
        )
        pages.append(
            PageRecord(
                url=item.url,
                final_url=result.final_url,
                status=result.status,
                content_hash=content_hash,
                page_type=page_type,
                depth=item.depth,
                raw_html_path=raw_path,
                cleaned_text_path=clean_path,
                meta_path=meta_path,
            )
        )

        if profile and profile.is_target_page_type(page_type):
            entities = await extract_entities_from_page(
                result.final_url,
                cleaned,
                page_type,
                profile,
                spec,
            )
            for ent in entities:
                path = storage.write_entity(ent)
                storage.append_entities_jsonl(ent)
                entity_paths.append(path)
                all_entities.append(ent)

        if item.depth < max_depth and profile and "html" in result.content_type.lower():
            links = await discover_links(
                html,
                result.final_url,
                profile,
                spec,
                same_domain_only=same_domain_only,
            )
            for link in links:
                frontier.enqueue(link, depth=item.depth + 1)

    # Phase 3: assets
    asset_refs: list[AssetRef] = await download_entity_assets(all_entities, spec, storage, fetcher)
    asset_paths = [r.storage_uri for r in asset_refs]

    manifest = build_manifest(
        run_id=run_id,
        pipeline_name=pipeline_name,
        started_at=started_at,
        crawl_edges=crawl_edges,
        max_depth=max_depth,
        max_pages=max_pages,
        extraction_goal=spec.goal,
        entity_type=spec.entity_type,
        pages=pages,
        entity_paths=entity_paths,
        asset_paths=asset_paths,
        site_profile_paths=site_profile_paths,
    )
    manifest_path = storage.write_manifest(manifest)

    return {
        "crawl_root": storage.base_uri,
        "manifest_path": manifest_path,
        "entity_count": len(entity_paths),
        "asset_count": len(asset_paths),
        "pages_visited": len(pages),
        "site_profiles": {d: p.model_dump() for d, p in profiles_by_domain.items()},
    }
