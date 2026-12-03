from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RunTriggerRequest(BaseModel):
    context: dict = Field(default_factory=dict)
    target_node_id: str | None = None
    node_env: str | None = None


class ProgressView(BaseModel):
    """Live, fine-grained progress overlay from the worker-state side channel."""

    message: str = ""
    processed: int | None = None
    total: int | None = None
    node_id: str | None = None
    phase: str | None = None
    updated_at: float | None = None


class NodeExecutionResponse(BaseModel):
    id: str
    node_id: str
    node_type: str
    status: str
    error_message: str | None
    artifact_path: str | None
    duration_ms: int | None
    started_at: datetime | None
    finished_at: datetime | None
    progress: ProgressView | None = None

    model_config = {"from_attributes": True}


class RunResponse(BaseModel):
    id: str
    pipeline_id: str
    pipeline_name: str | None = None
    status: str
    context: dict | None
    node_env: str | None = None
    target_node_id: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class RunDetailResponse(RunResponse):
    node_executions: list[NodeExecutionResponse] = Field(default_factory=list)
    progress: ProgressView | None = None


class RunLogLineResponse(BaseModel):
    seq: int
    ts: datetime
    level: str
    logger: str
    node_id: str | None
    message: str


class RunLogsResponse(BaseModel):
    lines: list[RunLogLineResponse]
    next_after_seq: int
    has_more: bool
