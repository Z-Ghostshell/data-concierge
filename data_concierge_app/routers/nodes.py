"""Node type registry routes."""

from __future__ import annotations

from fastapi import APIRouter

from data_concierge_app.engine.registry import get_registry
from data_concierge_app.schemas.node import NodeTypeInfo

router = APIRouter(prefix="/api/v1/nodes", tags=["nodes"])


@router.get("", response_model=list[NodeTypeInfo])
def list_node_types() -> list[NodeTypeInfo]:
    registry = get_registry()
    registry.ensure_loaded()
    return [NodeTypeInfo.model_validate(entry) for entry in registry.list_types()]
