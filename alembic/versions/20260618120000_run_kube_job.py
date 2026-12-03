"""run kube_job_name

Revision ID: dc019
Revises: dc018
Create Date: 2026-06-18

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc019"
down_revision: str | Sequence[str] | None = "dc018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("kube_job_name", sa.String(253), nullable=True))


def downgrade() -> None:
    op.drop_column("runs", "kube_job_name")
