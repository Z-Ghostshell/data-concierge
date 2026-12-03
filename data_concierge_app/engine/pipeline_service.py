"""Pipeline CRUD operations."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_concierge_app.database.models.edge import Edge
from data_concierge_app.database.models.pipeline import Pipeline
from data_concierge_app.schemas.pipeline import ContextFieldSchema, NodeDefinition, PipelineDefinition


class PipelineAlreadyExistsError(Exception):
    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(name)


def get_pipeline_by_id_or_name(db: Session, pipeline_id_or_name: str) -> Pipeline | None:
    """Resolve a pipeline by primary key id or unique name."""
    pipeline = db.query(Pipeline).filter(Pipeline.id == pipeline_id_or_name).first()
    if pipeline is not None:
        return pipeline
    return db.query(Pipeline).filter(Pipeline.name == pipeline_id_or_name).first()


def load_pipeline(
    db: Session,
    definition: PipelineDefinition,
    *,
    update: bool = False,
) -> tuple[Pipeline, Literal["created", "updated"]]:
    """Create a pipeline, or update an existing one by name when ``update=True``."""
    existing = db.query(Pipeline).filter(Pipeline.name == definition.name).first()
    if existing and not update:
        raise PipelineAlreadyExistsError(definition.name)
    created = existing is None
    pipeline = create_or_update_pipeline(db, definition)
    return pipeline, "created" if created else "updated"


def create_or_update_pipeline(db: Session, definition: PipelineDefinition) -> Pipeline:
    """Create a new pipeline or update an existing one by name."""
    raw_def = _definition_to_dict(definition)
    existing = db.query(Pipeline).filter(Pipeline.name == definition.name).first()

    if existing:
        _update_pipeline_record(existing, definition, raw_def)
        _replace_pipeline_edges(db, existing.id, definition.edges)
        return existing

    pipeline = _new_pipeline(definition, raw_def)
    db.add(pipeline)
    _replace_pipeline_edges(db, pipeline.id, definition.edges)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        recovered = _upsert_pipeline_on_name_conflict(db, definition, raw_def)
        _update_pipeline_record(recovered, definition, raw_def)
        _replace_pipeline_edges(db, recovered.id, definition.edges)
        db.flush()
        return recovered
    return pipeline


def _new_pipeline(definition: PipelineDefinition, raw_def: dict) -> Pipeline:
    return Pipeline(
        id=str(uuid.uuid4()),
        name=definition.name,
        description=definition.description,
        definition=raw_def,
        schedule_cron=definition.schedule,
        enabled=True,
        context_schema=_context_schema_to_db(definition.context_schema),
        groups=definition.groups if definition.groups is not None else [],
    )


def _update_pipeline_record(existing: Pipeline, definition: PipelineDefinition, raw_def: dict) -> None:
    existing.description = definition.description
    existing.definition = raw_def
    existing.schedule_cron = definition.schedule
    existing.context_schema = _context_schema_to_db(definition.context_schema)
    if definition.groups is not None:
        existing.groups = definition.groups


def _replace_pipeline_edges(db: Session, pipeline_id: str, edges: list) -> None:
    db.query(Edge).filter(Edge.pipeline_id == pipeline_id).delete()
    for edge_def in edges:
        db.add(
            Edge(
                id=str(uuid.uuid4()),
                pipeline_id=pipeline_id,
                source_node_id=edge_def.source,
                target_node_id=edge_def.target,
                output_key=edge_def.output_key,
                input_key=edge_def.input_key,
            )
        )


def _upsert_pipeline_on_name_conflict(db: Session, definition: PipelineDefinition, raw_def: dict) -> Pipeline:
    """Revive a pipeline row reserved by an invisible/deleted unique-index entry."""
    dialect = db.get_bind().dialect.name
    values: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "name": definition.name,
        "description": definition.description,
        "definition": raw_def,
        "schedule_cron": definition.schedule,
        "enabled": True,
        "context_schema": _context_schema_to_db(definition.context_schema),
        "groups": definition.groups if definition.groups is not None else [],
    }
    update_fields = {key: value for key, value in values.items() if key != "id"}
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as dialect_insert
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as dialect_insert
    else:
        raise RuntimeError(f"pipeline name upsert is not supported for dialect {dialect!r}")

    stmt = dialect_insert(Pipeline).values(**values).on_conflict_do_update(index_elements=[Pipeline.name], set_=update_fields).returning(Pipeline)
    return db.scalars(stmt).one()


def _context_schema_to_db(schema: dict[str, ContextFieldSchema | dict]) -> dict | None:
    if not schema:
        return None
    out: dict[str, dict] = {}
    for key, value in schema.items():
        if isinstance(value, dict):
            out[key] = value
        else:
            out[key] = value.model_dump()
    return out


def _node_to_dict(node: NodeDefinition) -> dict:
    raw: dict = {
        "id": node.id,
        "type": node.type,
        "params": node.params,
        "materialize": node.materialize,
        "max_retries": node.max_retries,
        "retry_delay_seconds": node.retry_delay_seconds,
    }
    if node.node_env is not None:
        raw["node_env"] = node.node_env
    return raw


def _definition_to_dict(definition: PipelineDefinition) -> dict:
    """Convert a PipelineDefinition to the raw dict stored in the DB."""
    raw: dict = {
        "name": definition.name,
        "description": definition.description,
        "schedule": definition.schedule,
        "nodes": [_node_to_dict(n) for n in definition.nodes],
        "edges": [
            {
                "from": e.source,
                "to": e.target,
                "output_key": e.output_key,
                "input_key": e.input_key,
            }
            for e in definition.edges
        ],
    }
    if definition.default_node_env is not None:
        raw["default_node_env"] = definition.default_node_env
    if definition.groups is not None:
        raw["groups"] = definition.groups
    return raw
