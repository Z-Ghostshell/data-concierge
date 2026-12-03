"""feature extraction plans and stack snapshots

Revision ID: dc010
Revises: dc009
Create Date: 2026-06-02

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "dc010"
down_revision: str | Sequence[str] | None = "dc009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feature_extraction_plans",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("signal_entity_id", sa.String(36), sa.ForeignKey("signal_entities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("dsl", JSONB, nullable=False),
        sa.Column("analyzer_type", sa.String(64), nullable=False, server_default="json_feature"),
        sa.Column("created_by_run_id", sa.String(36), sa.ForeignKey("runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("signal_entity_id", "version", name="uq_feature_plan_entity_version"),
    )
    op.create_index("ix_feature_plans_entity", "feature_extraction_plans", ["signal_entity_id"])

    op.create_table(
        "feature_stack_snapshots",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("signal_entity_id", sa.String(36), sa.ForeignKey("signal_entities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_id", sa.String(36), sa.ForeignKey("feature_extraction_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_version", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("key_prefix", sa.Text(), nullable=True),
        sa.Column("statistics", JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_feature_stack_entity", "feature_stack_snapshots", ["signal_entity_id"])
    op.create_index("ix_feature_stack_created", "feature_stack_snapshots", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_feature_stack_created", table_name="feature_stack_snapshots")
    op.drop_index("ix_feature_stack_entity", table_name="feature_stack_snapshots")
    op.drop_table("feature_stack_snapshots")
    op.drop_index("ix_feature_plans_entity", table_name="feature_extraction_plans")
    op.drop_table("feature_extraction_plans")
