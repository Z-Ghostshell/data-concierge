"""run log lines table

Revision ID: dc014
Revises: dc013
Create Date: 2026-06-13

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc014"
down_revision: str | Sequence[str] | None = "dc013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "run_log_lines",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),  # BIGINT on Postgres
        sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("level", sa.String(10), nullable=False),
        sa.Column("logger", sa.String(255), nullable=False),
        sa.Column("node_id", sa.String(255), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_run_log_lines_run_id", "run_log_lines", ["run_id"])
    op.create_index("ix_run_log_lines_run_id_id", "run_log_lines", ["run_id", "id"])


def downgrade() -> None:
    op.drop_index("ix_run_log_lines_run_id_id", table_name="run_log_lines")
    op.drop_index("ix_run_log_lines_run_id", table_name="run_log_lines")
    op.drop_table("run_log_lines")
