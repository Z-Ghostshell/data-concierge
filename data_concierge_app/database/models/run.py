from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from data_concierge_app.database.connection import Base
from data_concierge_app.database.enums import RunStatus


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    pipeline_id: Mapped[str] = mapped_column(String(36), ForeignKey("pipelines.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default=RunStatus.PENDING.value, nullable=False)
    context: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    node_env: Mapped[str | None] = mapped_column(String(255), nullable=True)
    target_node_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cancel_from_node_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    kube_job_name: Mapped[str | None] = mapped_column(String(253), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    pipeline: Mapped["Pipeline"] = relationship("Pipeline", back_populates="runs")  # noqa: F821
    node_executions: Mapped[list["NodeExecution"]] = relationship("NodeExecution", back_populates="run", cascade="all, delete-orphan")  # noqa: F821
    log_lines: Mapped[list["RunLogLine"]] = relationship("RunLogLine", back_populates="run", cascade="all, delete-orphan")  # noqa: F821
