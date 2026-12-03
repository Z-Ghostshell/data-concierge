"""time series analyzer config on entities

Revision ID: dc013
Revises: dc012
Create Date: 2026-06-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "dc013"
down_revision: str | Sequence[str] | None = "dc012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "signal_entities",
        sa.Column("time_series_analyzer_config", JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("signal_entities", "time_series_analyzer_config")
