"""signal store catalog tables

Revision ID: dc007
Revises: dc006
Create Date: 2026-06-01

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "dc007"
down_revision: str | Sequence[str] | None = "dc006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "signal_backends",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("config", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "signal_entities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("entity_type", sa.String(32), nullable=False),
        sa.Column("backend_id", sa.String(64), sa.ForeignKey("signal_backends.id"), nullable=False),
        sa.Column("table_name", sa.String(128), nullable=False),
        sa.Column("key_hint", sa.Text(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_signal_entities_slug", "signal_entities", ["slug"], unique=True)

    op.execute(sa.text("INSERT INTO signal_backends (id, kind, display_name, config) VALUES ('default', 'postgres', 'Default signal store', '{}')"))


def downgrade() -> None:
    op.drop_index("ix_signal_entities_slug", table_name="signal_entities")
    op.drop_table("signal_entities")
    op.drop_table("signal_backends")
