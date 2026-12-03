from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from data_concierge_app.config_keys import CONFIG_KEYS
from data_concierge_app.database.models.node_env import NodeEnv
from data_concierge_app.database.models.node_env_variable import NodeEnvVariable


def list_all(db: Session) -> list[NodeEnv]:
    return list(db.scalars(select(NodeEnv).options(selectinload(NodeEnv.variables)).order_by(NodeEnv.name)).all())


def get_by_id(db: Session, node_env_id: str) -> NodeEnv | None:
    return db.scalar(select(NodeEnv).where(NodeEnv.id == node_env_id).options(selectinload(NodeEnv.variables)))


def get_by_name(db: Session, name: str) -> NodeEnv | None:
    return db.scalar(select(NodeEnv).where(NodeEnv.name == name).options(selectinload(NodeEnv.variables)))


def get_by_name_with_variables(db: Session, name: str) -> NodeEnv | None:
    return get_by_name(db, name)


def create(db: Session, *, name: str, description: str | None = None) -> NodeEnv:
    row = NodeEnv(id=str(uuid.uuid4()), name=name.strip(), description=description)
    db.add(row)
    db.flush()
    for key in CONFIG_KEYS:
        db.add(NodeEnvVariable(node_env_id=row.id, key=key, value=""))
    db.commit()
    db.refresh(row)
    return row


def update_meta(db: Session, node_env_id: str, *, name: str | None = None, description: str | None = None) -> NodeEnv | None:
    row = db.get(NodeEnv, node_env_id)
    if row is None:
        return None
    if name is not None:
        row.name = name.strip()
    if description is not None:
        row.description = description
    db.commit()
    db.refresh(row)
    return row


def delete(db: Session, node_env_id: str) -> bool:
    row = db.get(NodeEnv, node_env_id)
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True


def bulk_upsert_variables(
    db: Session,
    node_env_id: str,
    updates: list[tuple[str, str]],
) -> list[NodeEnvVariable]:
    row = get_by_id(db, node_env_id)
    if row is None:
        return []
    by_key = {v.key: v for v in row.variables}
    result: list[NodeEnvVariable] = []
    for key, value in updates:
        if key in by_key:
            if value == "":
                db.delete(by_key[key])
            else:
                by_key[key].value = value
                result.append(by_key[key])
        elif value:
            var = NodeEnvVariable(node_env_id=node_env_id, key=key, value=value)
            db.add(var)
            result.append(var)
    db.commit()
    if row:
        db.refresh(row)
    return result


def names_exist(db: Session, names: set[str]) -> set[str]:
    if not names:
        return set()
    found = set(db.scalars(select(NodeEnv.name).where(NodeEnv.name.in_(names))).all())
    return names - found
