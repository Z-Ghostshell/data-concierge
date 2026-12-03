"""run cancel_from_node_id

Revision ID: dc017
Revises: dc016
Create Date: 2026-06-16

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc017"
down_revision: str | Sequence[str] | None = "dc016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("cancel_from_node_id", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("runs", "cancel_from_node_id")
