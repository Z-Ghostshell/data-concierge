from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from data_concierge_app.database.connection import Base


class SignalEntityVersion(Base):
    __tablename__ = "signal_entity_versions"

    entity_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("signal_entities.id", ondelete="CASCADE"),
        primary_key=True,
    )
    version: Mapped[str] = mapped_column(String(32), primary_key=True)
    annotation: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    entity: Mapped[SignalEntity] = relationship("SignalEntity", back_populates="versions")  # noqa: F821
