from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class NodeDefinition(BaseModel):
    id: str
    type: str
    params: dict = Field(default_factory=dict)
    materialize: bool = False
    max_retries: int = 0
    retry_delay_seconds: float = 5.0
    node_env: str | None = None


class EdgeDefinition(BaseModel):
    source: str = Field(alias="from")
    target: str = Field(alias="to")
    output_key: str | None = None
    input_key: str | None = None

    model_config = {"populate_by_name": True}


class ContextFieldSchema(BaseModel):
    type: str = "string"
    required: bool = False
    default: Any | None = None
    description: str | None = None
    placeholder: str | None = None


class PipelineDefinition(BaseModel):
    name: str
    description: str | None = None
    schedule: str | None = None
    default_node_env: str | None = None
    groups: list[str] | None = None
    context_schema: dict[str, ContextFieldSchema] = Field(default_factory=dict)
    nodes: list[NodeDefinition] = Field(default_factory=list)
    edges: list[EdgeDefinition] = Field(default_factory=list)


class PipelineResponse(BaseModel):
    id: str
    name: str
    description: str | None
    schedule_cron: str | None
    enabled: bool
    groups: list[str] = Field(default_factory=list)
    node_count: int
    edge_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PipelineDetailResponse(PipelineResponse):
    definition: dict
    context_schema: dict | None


class PipelineCreateRequest(BaseModel):
    definition: dict = Field(..., description="Full pipeline YAML as JSON")


class PipelineUpdateRequest(BaseModel):
    enabled: bool | None = None
    definition: dict | None = None
    groups: list[str] | None = None
    schedule_cron: str | None = None


class PipelineYamlFile(BaseModel):
    path: str = Field(..., description="Relative path or filename for the YAML file")
    content: str = Field(..., description="Raw YAML file content")


class PipelineLoadPreviewFile(BaseModel):
    path: str
    pipeline_names: list[str]
    action: str
    errors: list[str] = Field(default_factory=list)


class PipelineLoadPreviewRequest(BaseModel):
    files: list[PipelineYamlFile]
    update: bool = False


class PipelineLoadPreviewResponse(BaseModel):
    files: list[PipelineLoadPreviewFile]


class PipelineLoadRequest(BaseModel):
    files: list[PipelineYamlFile]
    selected_paths: list[str] = Field(..., description="Paths from the preview to load")
    update: bool = False


class PipelineLoadFileResult(BaseModel):
    path: str
    result: str
    pipeline_names: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class PipelineLoadResponse(BaseModel):
    created: int = 0
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    files: list[PipelineLoadFileResult]
