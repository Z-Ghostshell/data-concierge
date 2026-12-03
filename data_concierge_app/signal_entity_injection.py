"""Apply ``signal_entity_injections`` blocks from pipeline YAML at load time."""

from __future__ import annotations

import importlib
from typing import Any

from sqlalchemy.orm import Session

from data_concierge_app.signal_store import catalog
from data_concierge_app.signal_store.ddl import ensure_entity_table
from data_concierge_app.signal_store.migrate_version_column import upgrade_entity_table_version_column
from data_concierge_app.signal_store.version_service import seed_initial_version
from data_concierge_app.signal_viewer.inspectors import validate_inspector_id

_SCHEMA_PACKAGE = "data_concierge_app.signal_store.schemas"


def resolve_injection_spec(spec: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Resolve payload_schema and key_hint from a catalog injection spec."""
    if spec.get("payload_schema") is not None:
        return spec.get("payload_schema"), spec.get("key_hint")

    module_name = spec.get("schema_module")
    if not module_name:
        return None, spec.get("key_hint")

    mod = importlib.import_module(f"{_SCHEMA_PACKAGE}.{module_name}")
    schema: dict[str, Any] | None = None
    hint: str | None = spec.get("key_hint")
    for attr in dir(mod):
        if attr.endswith("_PAYLOAD_SCHEMA") and schema is None:
            value = getattr(mod, attr)
            if isinstance(value, dict):
                schema = value
        elif attr.endswith("_KEY_HINT") and hint is None:
            value = getattr(mod, attr)
            if isinstance(value, str):
                hint = value
    if schema is None:
        raise ValueError(f"schema_module {module_name!r} has no *_PAYLOAD_SCHEMA export")
    return schema, hint


def validate_injection_spec(spec: Any, *, label: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(spec, dict):
        return [f"{label}: must be a mapping"]
    if not spec.get("slug"):
        errors.append(f"{label}: missing slug")
    if not spec.get("display_name"):
        errors.append(f"{label}: missing display_name")
    entity_type = (spec.get("entity_type") or "document").strip().lower()
    if entity_type != "document":
        errors.append(f"{label}: entity_type must be document in v1")
    if not spec.get("payload_schema") and not spec.get("schema_module"):
        errors.append(f"{label}: requires payload_schema or schema_module")
    if spec.get("schema_module"):
        try:
            resolve_injection_spec(spec)
        except (ValueError, ModuleNotFoundError) as exc:
            errors.append(f"{label}: {exc}")
    viewer_inspector_id = spec.get("viewer_inspector_id")
    if viewer_inspector_id is not None and str(viewer_inspector_id).strip():
        try:
            validate_inspector_id(str(viewer_inspector_id))
        except ValueError as exc:
            errors.append(f"{label}: {exc}")
    return errors


def apply_signal_entity_injections(db: Session, injections: list[Any]) -> list[str]:
    """Create catalog entities from injection specs. Idempotent by slug. Returns slugs created."""
    created: list[str] = []
    for i, spec in enumerate(injections):
        if not isinstance(spec, dict):
            raise ValueError(f"signal_entity_injections[{i}] must be a mapping")
        slug = str(spec["slug"]).strip()
        viewer_inspector_id = spec.get("viewer_inspector_id")
        if viewer_inspector_id is not None and str(viewer_inspector_id).strip():
            viewer_inspector_id = validate_inspector_id(str(viewer_inspector_id))
        else:
            viewer_inspector_id = None

        payload_schema, key_hint = resolve_injection_spec(spec)
        row, was_created, revived = catalog.upsert_entity_for_injection(
            db,
            slug=slug,
            display_name=str(spec["display_name"]).strip(),
            entity_type=str(spec.get("entity_type") or "document"),
            key_hint=key_hint,
            payload_schema=payload_schema,
        )
        if was_created or revived:
            ensure_entity_table(row.table_name)
            upgrade_entity_table_version_column(row.table_name)
        if was_created:
            seed_initial_version(db, row.id)
            created.append(slug)

        if viewer_inspector_id and (was_created or not row.viewer_inspector_id):
            catalog.update_entity_metadata(db, slug, viewer_inspector_id=viewer_inspector_id)
        db.commit()
    return created
