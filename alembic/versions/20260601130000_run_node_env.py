"""add runs.node_env override column

Revision ID: dc005
Revises: dc004
Create Date: 2026-06-01

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc005"
down_revision: str | Sequence[str] | None = "dc004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("node_env", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("runs", "node_env")
