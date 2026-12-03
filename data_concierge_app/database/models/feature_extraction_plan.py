from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from data_concierge_app.database.connection import Base


class FeatureExtractionPlan(Base):
    __tablename__ = "feature_extraction_plans"
    __table_args__ = (UniqueConstraint("signal_entity_id", "version", name="uq_feature_plan_entity_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    signal_entity_id: Mapped[str] = mapped_column(String(36), ForeignKey("signal_entities.id", ondelete="CASCADE"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    dsl: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    analyzer_type: Mapped[str] = mapped_column(String(64), nullable=False, default="json_feature")
    created_by_run_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("runs.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    signal_entity: Mapped[SignalEntity] = relationship("SignalEntity", back_populates="feature_plans")  # noqa: F821
