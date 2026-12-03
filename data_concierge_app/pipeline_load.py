"""Load pipeline YAML file(s) into the database."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, NamedTuple

import click
import yaml
from sqlalchemy.orm import Session

from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.engine.parser import parse_pipeline_yaml, validate_pipeline_definition
from data_concierge_app.engine.pipeline_service import PipelineAlreadyExistsError, load_pipeline
from data_concierge_app.pipeline_bounds import expand_pipeline_yaml
from data_concierge_app.schemas.pipeline import PipelineDefinition
from data_concierge_app.signal_entity_injection import (
    apply_signal_entity_injections,
    validate_injection_spec,
)


class LoadYamlResult(NamedTuple):
    status: Literal["created", "updated", "skipped", "failed"]
    errors: list[str]


def collect_yaml_paths(path: Path) -> list[Path]:
    """Return a single YAML file or all *.yaml / *.yml under a directory (recursive)."""
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise click.ClickException(f"Not a file or directory: {path}")

    files = sorted(path.glob("**/*.yaml")) + sorted(path.glob("**/*.yml"))
    if not files:
        raise click.ClickException(f"No .yaml or .yml files under {path}")
    return files


def _read_definitions_from_content(content: str) -> tuple[list[PipelineDefinition], list[str], list[dict]]:
    raw = yaml.safe_load(content)
    if not raw:
        return [], ["Empty YAML file"], []

    injections_raw = raw.pop("signal_entity_injections", None) or []
    injection_errors: list[str] = []
    injections: list[dict] = []
    if injections_raw:
        if not isinstance(injections_raw, list):
            injection_errors.append("signal_entity_injections must be a list")
        else:
            for i, spec in enumerate(injections_raw):
                injection_errors.extend(validate_injection_spec(spec, label=f"signal_entity_injections[{i}]"))
                if isinstance(spec, dict):
                    injections.append(spec)

    try:
        raws = expand_pipeline_yaml(raw)
    except ValueError as exc:
        return [], [str(exc)], []

    definitions: list[PipelineDefinition] = []
    errors: list[str] = list(injection_errors)
    for i, item in enumerate(raws):
        label = item.get("name") or f"definition[{i}]"
        item_errors = validate_pipeline_definition(item)
        if item_errors:
            errors.extend(f"{label}: {err}" for err in item_errors)
            continue
        definitions.append(parse_pipeline_yaml(item))
    return definitions, errors, injections


def _read_definitions(path: Path) -> tuple[list[PipelineDefinition], list[str], list[dict]]:
    return _read_definitions_from_content(path.read_text(encoding="utf-8"))


def pipeline_exists(db: Session, name: str) -> bool:
    return db.query(Pipeline.id).filter(Pipeline.name == name).first() is not None


def preview_yaml_content(
    db: Session,
    path: str,
    content: str,
    *,
    update: bool,
) -> dict:
    """Preview one YAML file without writing. Returns path, pipeline_names, action, errors."""
    try:
        definitions, errors, _ = _read_definitions_from_content(content)
    except Exception as exc:
        return {
            "path": path,
            "pipeline_names": [],
            "action": "error",
            "errors": [f"Failed to read YAML: {exc}"],
        }

    if errors:
        return {"path": path, "pipeline_names": [], "action": "error", "errors": errors}

    if not definitions:
        return {
            "path": path,
            "pipeline_names": [],
            "action": "error",
            "errors": ["No valid pipeline definitions"],
        }

    names = [d.name for d in definitions]
    any_exists = any(pipeline_exists(db, name) for name in names)
    if any_exists and not update:
        action = "skip"
    elif any_exists:
        action = "update"
    else:
        action = "create"
    return {"path": path, "pipeline_names": names, "action": action, "errors": []}


def _echo_load_errors(label: str, errors: list[str]) -> None:
    click.echo(f"  ERROR: {label}:", err=True)
    for err in errors:
        click.echo(f"    {err}", err=True)


def load_yaml_content(
    db: Session,
    path: str,
    content: str,
    *,
    update: bool,
) -> LoadYamlResult:
    """Load one YAML file from in-memory content. Caller handles commit."""
    label = Path(path).name
    try:
        definitions, errors, injections = _read_definitions_from_content(content)
    except Exception as exc:
        msg = f"failed to read YAML: {exc}"
        click.echo(f"  ERROR: {label}: {msg}", err=True)
        return LoadYamlResult("failed", [msg])

    if errors:
        _echo_load_errors(label, errors)
        return LoadYamlResult("failed", errors)

    if not definitions:
        msg = "no valid pipeline definitions"
        click.echo(f"  ERROR: {label}: {msg}", err=True)
        return LoadYamlResult("failed", [msg])

    names = [d.name for d in definitions]
    any_exists = any(pipeline_exists(db, name) for name in names)
    if any_exists and not update:
        click.echo(
            f"  SKIP: {label} — pipeline(s) already exist: {', '.join(names)} (use --update to replace).",
            err=True,
        )
        return LoadYamlResult("skipped", [])

    if injections:
        try:
            created_slugs = apply_signal_entity_injections(db, injections)
        except Exception as exc:
            db.rollback()
            msg = f"signal entity injection failed: {exc}"
            click.echo(f"  ERROR: {label}: {msg}", err=True)
            return LoadYamlResult("failed", [msg])
        if created_slugs:
            click.echo(f"  {label}: registered signal entities: {', '.join(created_slugs)}")

    last_action: Literal["created", "updated"] = "created"
    try:
        for definition in definitions:
            _pipeline, last_action = load_pipeline(db, definition, update=update)
    except PipelineAlreadyExistsError as exc:
        db.rollback()
        msg = f"pipeline '{exc.name}' already exists. Use --update."
        click.echo(f"  ERROR: {label} — {msg}", err=True)
        return LoadYamlResult("failed", [msg])
    except Exception as exc:
        db.rollback()
        msg = f"pipeline load failed: {exc}"
        click.echo(f"  ERROR: {label}: {msg}", err=True)
        return LoadYamlResult("failed", [msg])

    loaded = ", ".join(names)
    click.echo(f"  {label}: pipeline(s) {loaded} {last_action}")
    return LoadYamlResult(last_action, [])


def load_yaml_file(
    db: Session,
    path: Path,
    *,
    update: bool,
    confirm: bool,
) -> Literal["created", "updated", "skipped", "failed"]:
    """Load one YAML file (and any ``bounds`` instances). Returns action, or skipped/failed."""
    try:
        definitions, errors, _ = _read_definitions(path)
    except Exception as exc:
        click.echo(f"  ERROR: {path}: failed to read YAML: {exc}", err=True)
        return "failed"

    if errors:
        click.echo(f"  ERROR: {path}:", err=True)
        for err in errors:
            click.echo(f"    {err}", err=True)
        return "failed"

    if not definitions:
        click.echo(f"  ERROR: {path}: no valid pipeline definitions", err=True)
        return "failed"

    names = [d.name for d in definitions]
    any_exists = any(pipeline_exists(db, name) for name in names)
    if any_exists and not update:
        click.echo(
            f"  SKIP: {path.name} — pipeline(s) already exist: {', '.join(names)} (use --update to replace).",
            err=True,
        )
        return "skipped"

    action_word = "update" if any_exists else "create"
    if not confirm:
        prompt = f"Load {path.name} → {len(definitions)} pipeline(s) ({action_word})?"
        if not click.confirm(prompt, default=True):
            click.echo(f"  Skipped {path.name}")
            return "skipped"

    result = load_yaml_content(db, str(path), path.read_text(encoding="utf-8"), update=update)
    if result.status in ("created", "updated"):
        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            click.echo(f"  ERROR: {path.name}: failed to commit pipeline load: {exc}", err=True)
            return "failed"
    return result.status


def load_yaml_paths(
    paths: list[Path],
    *,
    update: bool,
    confirm: bool,
) -> int:
    """Load multiple YAML files. Returns exit code (0 ok, 1 if any hard failures)."""
    from data_concierge_app.database.connection import get_db_session

    loaded = 0
    skipped = 0
    failed = 0

    with get_db_session() as db:
        for yaml_path in paths:
            result = load_yaml_file(db, yaml_path, update=update, confirm=confirm)
            if result in ("created", "updated"):
                loaded += 1
            elif result == "failed":
                db.rollback()
                failed += 1
            else:
                skipped += 1

    click.echo(f"Done: {loaded} loaded, {skipped} skipped.")
    return 1 if failed > 0 else 0
