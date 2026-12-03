"""signal_entities.payload_schema for catalog-defined row shape

Revision ID: dc008
Revises: dc007
Create Date: 2026-06-01

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "dc008"
down_revision: str | Sequence[str] | None = "dc007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "signal_entities",
        sa.Column("payload_schema", JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("signal_entities", "payload_schema")
