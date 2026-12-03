from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from data_concierge_app.database.connection import Base


class NodeEnvVariable(Base):
    __tablename__ = "node_env_variable"
    __table_args__ = (UniqueConstraint("node_env_id", "key", name="uq_node_env_variable_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    node_env_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("node_env.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    node_env: Mapped[NodeEnv] = relationship("NodeEnv", back_populates="variables")  # noqa: F821
