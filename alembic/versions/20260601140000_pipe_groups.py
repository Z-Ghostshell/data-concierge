"""add pipelines.groups JSONB column

Revision ID: dc006
Revises: dc005
Create Date: 2026-06-01

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "dc006"
down_revision: str | Sequence[str] | None = "dc005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "pipelines",
        sa.Column("groups", JSONB, nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("pipelines", "groups")
