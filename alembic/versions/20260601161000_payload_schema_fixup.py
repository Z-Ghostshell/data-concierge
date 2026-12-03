"""Ensure signal_entities.payload_schema exists.

Revision ID: dc009
Revises: dc008
Create Date: 2026-06-01

"""

from collections.abc import Sequence

from alembic import op

revision: str = "dc009"
down_revision: str | Sequence[str] | None = "dc008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE signal_entities ADD COLUMN IF NOT EXISTS payload_schema JSONB")


def downgrade() -> None:
    op.execute("ALTER TABLE signal_entities DROP COLUMN IF EXISTS payload_schema")
