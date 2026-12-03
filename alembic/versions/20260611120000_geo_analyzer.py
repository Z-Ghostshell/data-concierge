"""geo analyzer config on entities

Revision ID: dc012
Revises: dc011
Create Date: 2026-06-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "dc012"
down_revision: str | Sequence[str] | None = "dc011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "signal_entities",
        sa.Column("geo_analyzer_config", JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("signal_entities", "geo_analyzer_config")
