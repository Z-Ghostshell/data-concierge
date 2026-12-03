from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class FeatureAnalyzeRequest(BaseModel):
    sample_size: int = Field(default=100, ge=10, le=500)
    key_prefix: str | None = None
    regenerate_plan: bool = False
    plan_prompt_suffix: str | None = None


class FeatureAnalyzeResponse(BaseModel):
    run_id: str
    pipeline_id: str
    pipeline_name: str


class FeaturePlanResponse(BaseModel):
    id: str
    signal_entity_id: str
    signal_slug: str
    version: int
    dsl: dict[str, Any]
    analyzer_type: str
    created_by_run_id: str | None = None
    created_at: datetime


class FeaturePlanUpdateRequest(BaseModel):
    dsl: dict[str, Any]


class FeatureStackSnapshotResponse(BaseModel):
    id: str
    signal_entity_id: str
    signal_slug: str
    plan_id: str
    plan_version: int
    run_id: str | None = None
    sample_size: int
    key_prefix: str | None = None
    statistics: dict[str, Any]
    created_at: datetime


class FeatureStackExecuteRequest(BaseModel):
    sample_size: int = Field(default=100, ge=10, le=500)
    key_prefix: str | None = None
    regenerate_plan: bool = False
    dsl: dict[str, Any] | None = None
    plan_prompt_suffix: str | None = None


class FeatureStackExecuteResponse(BaseModel):
    signal_slug: str
    sample_size: int
    key_prefix: str | None = None
    plan_version: int | None = None
    plan_dsl: dict[str, Any]
    statistics: dict[str, Any]
    snapshot_id: str | None = None


class MixedShapeFeatureMiss(BaseModel):
    name: str
    path: str
    miss_count: int
    miss_rate: float


class MixedShapeSampleFailure(BaseModel):
    row_index: int
    missing_features: list[str]
    missing_paths: list[str]
    row_feature_miss_rate: float | None = None


class MixedShapeErrorDetail(BaseModel):
    """422 response body when plan validation fails on mixed JSON shapes."""

    kind: str = "mixed_shape"
    summary: dict[str, Any]
    features: list[MixedShapeFeatureMiss]
    sample_failures: list[MixedShapeSampleFailure] = Field(default_factory=list)
    payload_keys: list[dict[str, Any]] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
