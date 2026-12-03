from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class NodeEnvVariableItem(BaseModel):
    key: str
    value: str = ""
    value_masked: str | None = None
    is_secret: bool = False


class NodeEnvSummary(BaseModel):
    id: str
    name: str
    description: str | None
    variable_count: int
    created_at: datetime
    updated_at: datetime


class NodeEnvDetail(NodeEnvSummary):
    variables: list[NodeEnvVariableItem]


class NodeEnvCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None


class NodeEnvUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None


class NodeEnvVariableUpdateItem(BaseModel):
    key: str
    value: str = ""


class NodeEnvVariablesBulkUpdate(BaseModel):
    updates: list[NodeEnvVariableUpdateItem]
