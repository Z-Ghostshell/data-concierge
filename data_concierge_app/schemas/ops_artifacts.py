"""Pydantic schemas for ops artifact cleanup API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ArtifactTier = Literal["signal", "failed", "bronze_only", "orphan"]


class ArtifactPurgeRequest(BaseModel):
    tiers: list[ArtifactTier] = Field(default_factory=lambda: ["signal", "failed"])
    signal_retention_days: int | None = None
    failed_retention_days: int | None = None
    bronze_only_retention_days: int | None = None
    orphan_days: int | None = None
    limit: int = Field(default=50, ge=1, le=500)
    confirm: bool = False


class ArtifactPathUsage(BaseModel):
    name: str
    bytes: int


class ArtifactSummaryResponse(BaseModel):
    artifact_root: str
    storage: str
    total_bytes: int | None = None
    used_bytes: int | None = None
    free_bytes: int | None = None
    top_level: list[ArtifactPathUsage] = Field(default_factory=list)
    defaults: dict[str, int | bool] = Field(default_factory=dict)


class PurgeItemResponse(BaseModel):
    run_id: str | None = None
    pipeline_name: str | None = None
    tier: ArtifactTier | None = None
    bytes: int = 0
    paths: list[str] = Field(default_factory=list)
    action: str
    skipped_reason: str | None = None


class PurgeReportResponse(BaseModel):
    dry_run: bool
    runs_eligible: int
    runs_deleted: int
    orphans_deleted: int = 0
    bytes_freed: int
    items: list[PurgeItemResponse] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
