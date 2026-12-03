from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from data_concierge_app.config_keys import CONFIG_KEYS, SECRET_KEYS
from data_concierge_app.config_resolver import mask_secret
from data_concierge_app.crud import node_env as node_env_crud
from data_concierge_app.database.connection import get_db
from data_concierge_app.deps.admin import require_admin_key
from data_concierge_app.schemas.node_env import (
    NodeEnvCreateRequest,
    NodeEnvDetail,
    NodeEnvSummary,
    NodeEnvUpdateRequest,
    NodeEnvVariableItem,
    NodeEnvVariablesBulkUpdate,
)

router = APIRouter(prefix="/api/v1/node-envs", tags=["node-envs"])


def _variable_items(variables: list) -> list[NodeEnvVariableItem]:
    by_key = {v.key: v for v in variables}
    items: list[NodeEnvVariableItem] = []
    for key in CONFIG_KEYS:
        row = by_key.get(key)
        value = row.value if row else ""
        is_secret = key in SECRET_KEYS
        items.append(
            NodeEnvVariableItem(
                key=key,
                value="" if is_secret else value,
                value_masked=mask_secret(value) if is_secret and value.strip() else None,
                is_secret=is_secret,
            )
        )
    return items


def _to_summary(row) -> NodeEnvSummary:
    return NodeEnvSummary(
        id=row.id,
        name=row.name,
        description=row.description,
        variable_count=len([v for v in row.variables if v.value.strip()]),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("", response_model=list[NodeEnvSummary])
def list_node_envs(db: Session = Depends(get_db)) -> list[NodeEnvSummary]:
    rows = node_env_crud.list_all(db)
    return [_to_summary(r) for r in rows]


@router.post("", response_model=NodeEnvDetail, status_code=status.HTTP_201_CREATED)
def create_node_env(
    payload: NodeEnvCreateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> NodeEnvDetail:
    name = payload.name.strip()
    if node_env_crud.get_by_name(db, name):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Profile {name!r} already exists")
    row = node_env_crud.create(db, name=name, description=payload.description)
    row = node_env_crud.get_by_id(db, row.id)
    assert row is not None
    return NodeEnvDetail(**_to_summary(row).model_dump(), variables=_variable_items(row.variables))


@router.get("/{node_env_id}", response_model=NodeEnvDetail)
def get_node_env(node_env_id: str, db: Session = Depends(get_db)) -> NodeEnvDetail:
    row = node_env_crud.get_by_id(db, node_env_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node environment not found")
    return NodeEnvDetail(**_to_summary(row).model_dump(), variables=_variable_items(row.variables))


@router.patch("/{node_env_id}", response_model=NodeEnvDetail)
def update_node_env(
    node_env_id: str,
    payload: NodeEnvUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> NodeEnvDetail:
    if payload.name is not None:
        existing = node_env_crud.get_by_name(db, payload.name.strip())
        if existing is not None and existing.id != node_env_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Name already in use")
    row = node_env_crud.update_meta(
        db,
        node_env_id,
        name=payload.name.strip() if payload.name is not None else None,
        description=payload.description,
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node environment not found")
    row = node_env_crud.get_by_id(db, node_env_id)
    assert row is not None
    return NodeEnvDetail(**_to_summary(row).model_dump(), variables=_variable_items(row.variables))


@router.delete("/{node_env_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_node_env(
    node_env_id: str,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> Response:
    if not node_env_crud.delete(db, node_env_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node environment not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{node_env_id}/variables", response_model=NodeEnvDetail)
def update_node_env_variables(
    node_env_id: str,
    payload: NodeEnvVariablesBulkUpdate,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin_key),
) -> NodeEnvDetail:
    invalid = [u.key for u in payload.updates if u.key not in CONFIG_KEYS]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown keys: {', '.join(invalid)}",
        )
    row = node_env_crud.get_by_id(db, node_env_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node environment not found")
    node_env_crud.bulk_upsert_variables(db, node_env_id, [(u.key, u.value) for u in payload.updates])
    row = node_env_crud.get_by_id(db, node_env_id)
    assert row is not None
    return NodeEnvDetail(**_to_summary(row).model_dump(), variables=_variable_items(row.variables))
