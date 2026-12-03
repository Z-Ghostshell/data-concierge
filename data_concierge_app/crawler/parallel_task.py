"""Build Parallel Task API requests from extraction specs."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from data_concierge_app.crawler.models import ExtractedEntity, ExtractionSpec

logger = logging.getLogger(__name__)

_FIELD_TYPE_MAP = {
    "string": "string",
    "number": "number",
    "boolean": "boolean",
    "url": "string",
    "array": "array",
    "object": "object",
}


def url_storage_key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def build_task_input(url: str, spec: ExtractionSpec) -> str:
    return f"Research and extract information from this website: {url}\n\nGoal: {spec.goal}\nEntity type: {spec.entity_type}"


def build_task_spec(spec: ExtractionSpec) -> dict[str, Any]:
    """Map ExtractionSpec to Parallel task_spec dict."""
    if spec.fields:
        properties: dict[str, Any] = {}
        required: list[str] = []
        for field in spec.fields:
            json_type = _FIELD_TYPE_MAP.get(field.type, "string")
            prop: dict[str, Any] = {"type": json_type}
            if field.hint:
                prop["description"] = field.hint
            properties[field.name] = prop
            if field.required:
                required.append(field.name)
        return {
            "input_schema": {
                "type": "text",
                "description": "Website URL and extraction goal to execute.",
            },
            "output_schema": {
                "type": "json",
                "json_schema": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                    "additionalProperties": False,
                },
            },
        }

    return {
        "input_schema": {
            "type": "text",
            "description": "The website URL and user extraction goal.",
        },
        "output_schema": {
            "type": "text",
            "description": (
                f"{spec.goal} Return a clear markdown report with inline citations that addresses the goal using only information from the site."
            ),
        },
    }


def serialize_run_result(run_result: Any) -> dict[str, Any]:
    """Convert Parallel SDK result object to a JSON-serializable dict."""
    if isinstance(run_result, dict):
        return run_result
    if hasattr(run_result, "model_dump"):
        return run_result.model_dump(mode="json")
    if hasattr(run_result, "dict"):
        return run_result.dict()
    output = getattr(run_result, "output", None)
    run = getattr(run_result, "run", None)
    return {
        "output": _serialize_output(output),
        "run": _serialize_run(run),
    }


def _serialize_run(run: Any) -> dict[str, Any] | None:
    if run is None:
        return None
    if hasattr(run, "model_dump"):
        return run.model_dump(mode="json")
    return {
        "run_id": getattr(run, "run_id", None),
        "status": getattr(run, "status", None),
        "processor": getattr(run, "processor", None),
    }


def _serialize_output(output: Any) -> dict[str, Any] | None:
    if output is None:
        return None
    if hasattr(output, "model_dump"):
        return output.model_dump(mode="json")
    if isinstance(output, dict):
        return output
    return {
        "type": getattr(output, "type", None),
        "content": getattr(output, "content", None),
        "basis": getattr(output, "basis", None),
    }


def entities_from_run_result(
    url: str,
    spec: ExtractionSpec,
    run_result: Any,
    *,
    default_confidence: float = 0.85,
) -> list[ExtractedEntity]:
    """Turn Parallel task output into ExtractedEntity records."""
    serialized = serialize_run_result(run_result)
    output = serialized.get("output") or {}
    output_type = output.get("type") or "text"
    content = output.get("content")
    basis = output.get("basis")

    entities: list[ExtractedEntity] = []

    if output_type == "json" and isinstance(content, dict):
        errors = spec.validate_payload(content)
        if errors:
            logger.warning("entity validation warnings for %s: %s", url, errors)
        payload = dict(content)
        if basis is not None:
            payload["_parallel_basis"] = basis
        entities.append(
            ExtractedEntity(
                entity_type=spec.entity_type,
                payload=payload,
                source_url=url,
                confidence=default_confidence,
            )
        )
        return entities

    if isinstance(content, str):
        try:
            parsed = json.loads(content)
            if isinstance(parsed, dict):
                errors = spec.validate_payload(parsed)
                if errors:
                    logger.warning("entity validation warnings for %s: %s", url, errors)
                payload = dict(parsed)
                if basis is not None:
                    payload["_parallel_basis"] = basis
                entities.append(
                    ExtractedEntity(
                        entity_type=spec.entity_type,
                        payload=payload,
                        source_url=url,
                        confidence=default_confidence,
                    )
                )
                return entities
        except json.JSONDecodeError:
            pass

    payload: dict[str, Any] = {
        "content": content if isinstance(content, str) else str(content),
    }
    if basis is not None:
        payload["_parallel_basis"] = basis
    entities.append(
        ExtractedEntity(
            entity_type=spec.entity_type,
            payload=payload,
            source_url=url,
            confidence=default_confidence,
        )
    )
    return entities
