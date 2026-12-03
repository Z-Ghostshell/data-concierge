"""Reserved revision (no domain tables).

Revision ID: dc002
Revises: dc001
Create Date: 2026-05-28

"""

from collections.abc import Sequence

revision: str = "dc002"
down_revision: str | Sequence[str] | None = "dc001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
