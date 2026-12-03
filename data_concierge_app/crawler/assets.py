"""Download and store assets referenced by extracted entities."""

from __future__ import annotations

import hashlib
import logging
import mimetypes
from urllib.parse import urlparse

from data_concierge_app.crawler.fetch import CrawlFetcher
from data_concierge_app.crawler.models import AssetRef, ExtractedEntity, ExtractionSpec
from data_concierge_app.crawler.storage import CrawlStorage

logger = logging.getLogger(__name__)

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}


def _asset_fields(spec: ExtractionSpec) -> set[str]:
    names = {f.name for f in spec.fields if f.type == "url"}
    names.add("image_url")
    return names


def _guess_ext(mime: str, url: str) -> str:
    ext = mimetypes.guess_extension(mime.split(";")[0].strip()) or ""
    if ext:
        return ext
    path = urlparse(url).path.lower()
    for candidate in _IMAGE_EXTENSIONS:
        if path.endswith(candidate):
            return candidate
    return ".bin"


async def download_entity_assets(
    entities: list[ExtractedEntity],
    spec: ExtractionSpec,
    storage: CrawlStorage,
    fetcher: CrawlFetcher,
) -> list[AssetRef]:
    fields = _asset_fields(spec)
    refs: list[AssetRef] = []
    for entity in entities:
        for name, value in entity.payload.items():
            if name not in fields or not isinstance(value, str):
                continue
            if not value.startswith(("http://", "https://")):
                continue
            try:
                data, mime = await fetcher.fetch_bytes(value)
            except Exception as e:
                logger.warning("asset download failed %s: %s", value, e)
                continue
            sha = hashlib.sha256(data).hexdigest()
            ext = _guess_ext(mime, value)
            path = storage.write_asset(sha, data, ext)
            refs.append(
                AssetRef(
                    source_url=value,
                    storage_uri=path,
                    mime=mime,
                    sha256=sha,
                    entity_id=entity.entity_id,
                    field_name=name,
                )
            )
    return refs
