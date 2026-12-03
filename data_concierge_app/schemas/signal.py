from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SignalBackendResponse(BaseModel):
    id: str
    kind: str
    display_name: str
    config: dict[str, Any] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SignalEntityResponse(BaseModel):
    id: str
    slug: str
    display_name: str
    entity_type: str
    backend_id: str
    table_name: str
    key_hint: str | None = None
    payload_schema: dict[str, Any] | None = None
    viewer_inspector_id: str | None = None
    active_read_version: str = "0.0.0"
    active_write_version: str = "0.0.0"
    next_version: str = "0.0.1"
    available_versions: list[str] = Field(default_factory=list)
    created_at: datetime
    row_count: int = 0

    model_config = {"from_attributes": True}


class SignalEntityVersionResponse(BaseModel):
    version: str
    row_count: int
    created_at: datetime
    is_active_read: bool
    is_active_write: bool
    annotation: str | None = None


class SignalVersionAnnotationUpdateRequest(BaseModel):
    annotation: str | None = None


class SignalVersionReplicateRequest(BaseModel):
    source_version: str
    target_version: str
    confirm_non_empty_target: bool = False


class SignalVersionReplicateResponse(BaseModel):
    rows_copied: int


class SignalActiveVersionsUpdateRequest(BaseModel):
    active_read_version: str | None = None
    active_write_version: str | None = None


class SignalNextVersionUpdateRequest(BaseModel):
    next_version: str


class SignalViewerDefinitionResponse(BaseModel):
    id: str
    label: str
    description: str | None = None
    match: dict[str, Any] | None = None


class SignalViewerConfigResponse(BaseModel):
    inspector_id: str
    available_inspectors: list[SignalViewerDefinitionResponse]


class SignalViewerConfigUpdateRequest(BaseModel):
    inspector_id: str


class SignalEntityCreateRequest(BaseModel):
    slug: str
    display_name: str
    entity_type: str = "document"
    backend_id: str = "default"
    key_hint: str | None = None
    payload_schema: dict[str, Any] | None = None


class SignalRowResponse(BaseModel):
    signal_key: str
    payload: dict[str, Any]
    updated_at: datetime
    source_run_id: str | None = None
    version: str | None = None


class SignalRowListResponse(BaseModel):
    items: list[SignalRowResponse]
    total: int
    limit: int
    offset: int


class SignalRowListParams(BaseModel):
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)
    key_prefix: str | None = None
    version: str | None = None


class SignalRowUpdateRequest(BaseModel):
    payload: dict[str, Any]
    version: str | None = None


class SignalRowCreateRequest(BaseModel):
    signal_key: str = Field(min_length=1, max_length=512)
    payload: dict[str, Any]
    version: str | None = None


class SignalRowDeleteRequest(BaseModel):
    keys: list[str] = Field(min_length=1, max_length=500)
    version: str | None = None


class SignalRowDeleteResponse(BaseModel):
    deleted: int
    not_found: list[str]
