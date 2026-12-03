"""Application settings (env-driven)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Local dev defaults — keep in sync with configs/backend/ports.yaml (data-concierge)
_DEFAULT_API_PORT = 8030
_DEFAULT_POSTGRES_HOST_PORT = 5436
_DEFAULT_POSTGRES_DATABASE = "data_concierge"
_DEFAULT_DATABASE_URL = f"postgresql://postgres:postgres@127.0.0.1:{_DEFAULT_POSTGRES_HOST_PORT}/{_DEFAULT_POSTGRES_DATABASE}"
_DEFAULT_SIGNAL_STORE_HOST_PORT = 5437
_DEFAULT_SIGNAL_STORE_DATABASE = "data_concierge_signals"
_DEFAULT_SIGNAL_STORE_DATABASE_URL = f"postgresql://postgres:postgres@127.0.0.1:{_DEFAULT_SIGNAL_STORE_HOST_PORT}/{_DEFAULT_SIGNAL_STORE_DATABASE}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    DATABASE_URL: str = _DEFAULT_DATABASE_URL
    SIGNAL_STORE_DATABASE_URL: str = _DEFAULT_SIGNAL_STORE_DATABASE_URL

    # Signal-store connection pool. The default SQLAlchemy pool (5 + 10 overflow)
    # is exhausted by bursty fan-out readers, which then 500 with QueuePool timeouts.
    SIGNAL_STORE_POOL_SIZE: int = 20
    SIGNAL_STORE_MAX_OVERFLOW: int = 40
    SIGNAL_STORE_POOL_TIMEOUT: float = 30.0

    CORS_ORIGINS: str = "http://localhost:3041,http://127.0.0.1:3041"

    ENVIRONMENT: str = "development"

    ARTIFACT_STORAGE: str = "local"
    ARTIFACT_LOCAL_ROOT: str = "/tmp/data-concierge-artifacts"
    ARTIFACT_GCS_BUCKET: str = ""

    OPENMETEO_BASE_URL: str = "https://api.open-meteo.com"

    OPENSKY_USERNAME: str = ""
    OPENSKY_PASSWORD: str = ""
    OPENSKY_BASE_URL: str = "https://opensky-network.org/api"

    CRAWLER_LLM_MODEL: str = "gemini-2.5-flash"
    MARKETING_LLM_MODEL: str = "gemini-2.5-flash"
    CRAWLER_MAX_PAGES_DEFAULT: int = 30
    CRAWLER_MAX_DEPTH_DEFAULT: int = 2
    CRAWLER_REQUEST_TIMEOUT_SECONDS: float = 30.0
    CRAWLER_RESPECT_ROBOTS: bool = True

    OPENAI_BASE_URL: str = ""
    OPENAI_API_KEY: str = ""

    PARALLEL_API_KEY: str = ""
    PARALLEL_PROCESSOR: str = "core-fast"
    PARALLEL_API_TIMEOUT_SECONDS: float = 3600.0
    PARALLEL_MAX_PARALLEL: int = 3

    DATA_CONCIERGE_ADMIN_API_KEY: str = ""

    RUN_LOG_RETENTION_DAYS: int = 30
    RUN_LOG_MIN_LEVEL: str = "INFO"
    RUN_LOG_FLUSH_INTERVAL_SECONDS: float = 2.0

    ARTIFACT_CLEANUP_ENABLED: bool = True
    ARTIFACT_SIGNAL_RETENTION_DAYS: int = 7
    ARTIFACT_FAILED_RUN_RETENTION_DAYS: int = 14
    ARTIFACT_BRONZE_ONLY_RETENTION_DAYS: int = 30
    ARTIFACT_ORPHAN_BRONZE_DAYS: int = 30

    MIGRATION_ENABLED: bool = False
    MIGRATION_DEPLOYMENT_ROLE: str = "local"
    MIGRATION_DEV_BASE_URL: str = ""
    MIGRATION_PROD_BASE_URL: str = ""
    MIGRATION_ROW_BATCH_SIZE: int = 2000

    # Run execution worker mode: in_node (in-process) or kube (reserved).
    WORKER_MODE: str = "in_node"
    WORKER_ID: str = ""
    WORKER_HEARTBEAT_INTERVAL_SECONDS: float = 30.0
    WORKER_STALE_AFTER_SECONDS: float = 90.0

    # Reserved for kube worker mode (not yet implemented).
    WORKER_KUBE_NAMESPACE: str = ""
    WORKER_KUBE_JOB_IMAGE: str = ""
    WORKER_KUBE_SERVICE_ACCOUNT: str = ""
    WORKER_KUBE_TTL_SECONDS: int = 86400
    WORKER_KUBE_BACKOFF_LIMIT: int = 0
    WORKER_KUBE_ACTIVE_DEADLINE_SECONDS: int = 86400
    WORKER_KUBE_ARTIFACTS_CLAIM: str = ""
    WORKER_KUBE_CONFIG_ASSETS_IMAGE: str = ""
    WORKER_KUBE_CONFIG_ASSETS_MOUNT_PATH: str = "/app/examples/config"
    WORKER_KUBE_IMAGE_PULL_SECRET: str = ""
    WORKER_KUBE_RECONCILE_INTERVAL_SECONDS: float = 60.0
    # JSON object with optional requests/limits maps, e.g.
    # {"requests":{"cpu":"500m","memory":"1Gi"},"limits":{"cpu":"2","memory":"8Gi"}}.
    WORKER_KUBE_JOB_RESOURCES: str = ""

    # Worker-state side channel (Redis) for live, fine-grained run progress.
    # Empty URL disables it; run status/cancel/heartbeat stay on Postgres.
    WORKER_STATE_REDIS_URL: str = ""
    WORKER_STATE_REDIS_PREFIX: str = "data-concierge"

    PIPELINES_CONFIG_DIR: str = "/app/examples/pipelines"
    AUTO_LOAD_PIPELINES: bool = True

    @field_validator("DATABASE_URL", "SIGNAL_STORE_DATABASE_URL", mode="before")
    @classmethod
    def _strip_database_url(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator("MIGRATION_ROW_BATCH_SIZE", mode="after")
    @classmethod
    def _clamp_migration_row_batch_size(cls, v: int) -> int:
        return max(1, min(v, 10_000))

    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


def default_api_port() -> int:
    return _DEFAULT_API_PORT


@lru_cache
def get_settings() -> Settings:
    return Settings()
