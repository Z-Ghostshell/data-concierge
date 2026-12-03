from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from data_concierge_app.database.connection import Base


class FeatureStackSnapshot(Base):
    __tablename__ = "feature_stack_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    signal_entity_id: Mapped[str] = mapped_column(String(36), ForeignKey("signal_entities.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("feature_extraction_plans.id", ondelete="CASCADE"), nullable=False)
    plan_version: Mapped[int] = mapped_column(Integer, nullable=False)
    run_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("runs.id", ondelete="SET NULL"), nullable=True)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    key_prefix: Mapped[str | None] = mapped_column(Text, nullable=True)
    statistics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    signal_entity: Mapped[SignalEntity] = relationship("SignalEntity", back_populates="feature_snapshots")  # noqa: F821
    plan: Mapped[FeatureExtractionPlan] = relationship("FeatureExtractionPlan")  # noqa: F821
