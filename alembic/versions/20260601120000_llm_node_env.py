"""add llm router node_env keys

Revision ID: dc004
Revises: dc003
Create Date: 2026-06-01

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc004"
down_revision: str | Sequence[str] | None = "dc003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_KEYS = ("LLM_ROUTER_BASE_URL", "LLM_ROUTER_API_KEY")


def upgrade() -> None:
    conn = op.get_bind()
    profile_ids = [row[0] for row in conn.execute(sa.text("SELECT id FROM node_env")).fetchall()]
    for node_env_id in profile_ids:
        for key in NEW_KEYS:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO node_env_variable (node_env_id, key, value)
                    SELECT :node_env_id, :key, ''
                    WHERE NOT EXISTS (
                        SELECT 1 FROM node_env_variable
                        WHERE node_env_id = :node_env_id AND key = :key
                    )
                    """
                ),
                {"node_env_id": node_env_id, "key": key},
            )


def downgrade() -> None:
    conn = op.get_bind()
    for key in NEW_KEYS:
        conn.execute(sa.text("DELETE FROM node_env_variable WHERE key = :key"), {"key": key})
