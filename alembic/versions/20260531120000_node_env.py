"""node_env and node_env_variable tables

Revision ID: dc003
Revises: dc002
Create Date: 2026-05-31

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc003"
down_revision: str | Sequence[str] | None = "dc002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ALLOWLIST_KEYS = (
    "OPENAI_BASE_URL",
    "OPENAI_API_KEY",
    "PARALLEL_API_KEY",
    "PARALLEL_PROCESSOR",
    "PARALLEL_API_TIMEOUT_SECONDS",
    "PARALLEL_MAX_PARALLEL",
)


def upgrade() -> None:
    op.create_table(
        "node_env",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(255), unique=True, nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_node_env_name", "node_env", ["name"])

    op.create_table(
        "node_env_variable",
        sa.Column("id", sa.Integer, autoincrement=True, primary_key=True),
        sa.Column("node_env_id", sa.String(36), sa.ForeignKey("node_env.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key", sa.String(128), nullable=False),
        sa.Column("value", sa.Text, nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("node_env_id", "key", name="uq_node_env_variable_key"),
    )
    op.create_index("ix_node_env_variable_node_env_id", "node_env_variable", ["node_env_id"])

    conn = op.get_bind()
    default_id = "00000000-0000-4000-8000-000000000001"
    conn.execute(
        sa.text("INSERT INTO node_env (id, name, description) VALUES (:id, :name, :description)"),
        {"id": default_id, "name": "default", "description": "Default integration profile (configure via dashboard)"},
    )
    for key in ALLOWLIST_KEYS:
        conn.execute(
            sa.text("INSERT INTO node_env_variable (node_env_id, key, value) VALUES (:node_env_id, :key, '')"),
            {"node_env_id": default_id, "key": key},
        )


def downgrade() -> None:
    op.drop_table("node_env_variable")
    op.drop_table("node_env")
