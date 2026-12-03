"""signal viewer inspector on entities

Revision ID: dc011
Revises: dc010
Create Date: 2026-06-10

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc011"
down_revision: str | Sequence[str] | None = "dc010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "signal_entities",
        sa.Column("viewer_inspector_id", sa.String(64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("signal_entities", "viewer_inspector_id")
