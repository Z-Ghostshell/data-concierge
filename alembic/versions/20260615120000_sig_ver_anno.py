"""signal version annotation

Revision ID: dc016
Revises: dc015
Create Date: 2026-06-15

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc016"
down_revision: str | Sequence[str] | None = "dc015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "signal_entity_versions",
        sa.Column("annotation", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("signal_entity_versions", "annotation")
