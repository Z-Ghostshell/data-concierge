from __future__ import annotations

from pydantic import BaseModel, Field


class RunEnvironmentVariable(BaseModel):
    key: str
    configured: bool
    is_secret: bool
    value: str | None = None
    value_masked: str | None = None
    source: str | None = None  # profile | host


class RunNodeEnvironment(BaseModel):
    node_id: str
    node_type: str
    execution_status: str
    profile_name: str | None
    profile_exists: bool
    variables: list[RunEnvironmentVariable] = Field(default_factory=list)
    llm_router_ready: bool = True
    warnings: list[str] = Field(default_factory=list)


class RunEnvironmentResponse(BaseModel):
    pipeline_id: str
    pipeline_name: str | None = None
    default_node_env: str | None = None
    run_node_env: str | None = None
    nodes: list[RunNodeEnvironment] = Field(default_factory=list)
