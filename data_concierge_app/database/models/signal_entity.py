from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from data_concierge_app.database.connection import Base


class SignalEntity(Base):
    __tablename__ = "signal_entities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    backend_id: Mapped[str] = mapped_column(String(64), ForeignKey("signal_backends.id"), nullable=False)
    table_name: Mapped[str] = mapped_column(String(128), nullable=False)
    key_hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_schema: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    viewer_inspector_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    geo_analyzer_config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    time_series_analyzer_config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    active_read_version: Mapped[str] = mapped_column(String(32), nullable=False, server_default="0.0.0")
    active_write_version: Mapped[str] = mapped_column(String(32), nullable=False, server_default="0.0.0")
    next_version: Mapped[str] = mapped_column(String(32), nullable=False, server_default="0.0.1")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    backend: Mapped[SignalBackend] = relationship("SignalBackend", back_populates="entities")  # noqa: F821
    versions: Mapped[list[SignalEntityVersion]] = relationship(  # noqa: F821
        "SignalEntityVersion",
        back_populates="entity",
        cascade="all, delete-orphan",
        order_by="SignalEntityVersion.version",
    )
    feature_plans: Mapped[list[FeatureExtractionPlan]] = relationship(  # noqa: F821
        "FeatureExtractionPlan", back_populates="signal_entity", cascade="all, delete-orphan"
    )
    feature_snapshots: Mapped[list[FeatureStackSnapshot]] = relationship(  # noqa: F821
        "FeatureStackSnapshot", back_populates="signal_entity", cascade="all, delete-orphan"
    )
