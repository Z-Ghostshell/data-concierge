"""signal entity data versions

Revision ID: dc015
Revises: dc014
Create Date: 2026-06-14

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "dc015"
down_revision: str | Sequence[str] | None = "dc014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "signal_entities",
        sa.Column("active_read_version", sa.String(32), nullable=False, server_default="0.0.0"),
    )
    op.add_column(
        "signal_entities",
        sa.Column("active_write_version", sa.String(32), nullable=False, server_default="0.0.0"),
    )
    op.add_column(
        "signal_entities",
        sa.Column("next_version", sa.String(32), nullable=False, server_default="0.0.1"),
    )

    op.create_table(
        "signal_entity_versions",
        sa.Column("entity_id", sa.String(36), sa.ForeignKey("signal_entities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("entity_id", "version"),
    )

    conn = op.get_bind()
    entities = conn.execute(sa.text("SELECT id FROM signal_entities WHERE deleted_at IS NULL")).fetchall()
    for (entity_id,) in entities:
        conn.execute(
            sa.text("INSERT INTO signal_entity_versions (entity_id, version) VALUES (:entity_id, '0.0.0') ON CONFLICT DO NOTHING"),
            {"entity_id": entity_id},
        )


def downgrade() -> None:
    op.drop_table("signal_entity_versions")
    op.drop_column("signal_entities", "next_version")
    op.drop_column("signal_entities", "active_write_version")
    op.drop_column("signal_entities", "active_read_version")
