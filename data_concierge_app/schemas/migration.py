from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SignalMigrationPiece = Literal["catalog", "rows", "plans"]
ConflictMode = Literal["upsert", "skip_existing"]
MigrationDirection = Literal["to_dev", "from_dev", "to_prod", "from_prod"]
MigrationDeploymentRole = Literal["local", "dev", "prod"]


class MigrationConfigResponse(BaseModel):
    enabled: bool
    deployment_role: MigrationDeploymentRole = "local"
    allowed_directions: list[MigrationDirection] = Field(default_factory=list)
    dev_base_url: str
    prod_base_url: str
    row_batch_size: int


class SignalMigrationRequest(BaseModel):
    slug: str
    pieces: list[SignalMigrationPiece] = Field(default_factory=lambda: ["catalog", "rows", "plans"])
    key_prefix: str | None = None
    row_version: str | None = None
    conflict_mode: ConflictMode = "upsert"
    direction: MigrationDirection = "to_dev"
    dev_admin_key: str
    dev_base_url: str | None = None
    wipe_target: bool = False


class SignalMigrationWipeRequest(BaseModel):
    slug: str
    pieces: list[SignalMigrationPiece] = Field(default_factory=list)
    row_version: str | None = None
    key_prefix: str | None = None
    dry_run: bool = False


class SignalMigrationWipeResponse(BaseModel):
    rows_deleted: int = 0
    plans_deleted: int = 0
    catalog_wiped: bool = False
    dry_run: bool = False


class WipeTargetCounts(BaseModel):
    rows: int = 0
    plans: int = 0
    catalog: bool = False


class SignalMigrationDevEntityRequest(BaseModel):
    slug: str
    dev_admin_key: str
    dev_base_url: str | None = None


class SignalMigrationDevEntityResponse(BaseModel):
    slug: str
    display_name: str
    active_read_version: str
    available_versions: list[str] = Field(default_factory=list)


class CatalogMigrationCounts(BaseModel):
    action: Literal["create", "update", "skip", "none"] = "none"


class RowsMigrationCounts(BaseModel):
    local_total: int = 0
    would_create: int = 0
    would_update: int = 0
    would_skip: int = 0


class PlansMigrationCounts(BaseModel):
    local_total: int = 0
    would_append: int = 0
    would_skip: int = 0


class SignalMigrationDryRunResponse(BaseModel):
    slug: str
    dev_base_url: str
    direction: MigrationDirection = "to_dev"
    catalog: CatalogMigrationCounts | None = None
    rows: RowsMigrationCounts | None = None
    plans: PlansMigrationCounts | None = None
    wipe: WipeTargetCounts | None = None


class SignalMigrationExecuteResponse(BaseModel):
    slug: str
    dev_base_url: str
    direction: MigrationDirection = "to_dev"
    catalog_applied: Literal["create", "update", "skip", "none"] = "none"
    rows_created: int = 0
    rows_updated: int = 0
    rows_skipped: int = 0
    plans_appended: int = 0
    wipe: WipeTargetCounts | None = None


class SignalExistsKeysRequest(BaseModel):
    slug: str
    keys: list[str] = Field(default_factory=list, max_length=10_000)
    version: str | None = None


class SignalExistsKeysResponse(BaseModel):
    existing: list[str]


class SignalMigrationCatalogPayload(BaseModel):
    slug: str
    display_name: str
    entity_type: str = "document"
    backend_id: str = "default"
    key_hint: str | None = None
    payload_schema: dict[str, Any] | None = None
    viewer_inspector_id: str | None = None
    geo_analyzer_config: dict[str, Any] | None = None
    time_series_analyzer_config: dict[str, Any] | None = None
    active_read_version: str = "0.0.0"
    active_write_version: str = "0.0.0"
    next_version: str = "0.0.1"
    available_versions: list[str] = Field(default_factory=lambda: ["0.0.0"])
    create: bool = False


class SignalMigrationRowPayload(BaseModel):
    signal_key: str
    payload: dict[str, Any]
    source_run_id: str | None = None
    version: str | None = None


class SignalMigrationPlanPayload(BaseModel):
    version: int
    dsl: dict[str, Any]
    analyzer_type: str = "json_feature"
    created_by_run_id: str | None = None


class SignalApplyBatchRequest(BaseModel):
    slug: str
    conflict_mode: ConflictMode = "upsert"
    catalog: SignalMigrationCatalogPayload | None = None
    rows: list[SignalMigrationRowPayload] = Field(default_factory=list)
    plans: list[SignalMigrationPlanPayload] = Field(default_factory=list)


class SignalApplyBatchResponse(BaseModel):
    catalog_applied: Literal["create", "update", "skip", "none"] = "none"
    rows_created: int = 0
    rows_updated: int = 0
    rows_skipped: int = 0
    plans_appended: int = 0
