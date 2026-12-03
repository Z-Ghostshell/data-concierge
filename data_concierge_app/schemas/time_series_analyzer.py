from __future__ import annotations

from pydantic import BaseModel, field_validator


class TimeSeriesAnalyzerConfig(BaseModel):
    timestamp_path: str = "$.updated_at"
    value_path: str = "$.value"
    timestamp_feature: str | None = None
    value_feature: str | None = None

    @field_validator("timestamp_path", "value_path")
    @classmethod
    def path_must_be_jsonpath(cls, v: str) -> str:
        if not v.startswith("$."):
            raise ValueError(f"path must start with $. (got {v!r})")
        return v


class TimeSeriesAnalyzerConfigResponse(BaseModel):
    config: TimeSeriesAnalyzerConfig


class TimeSeriesAnalyzerConfigUpdateRequest(BaseModel):
    config: TimeSeriesAnalyzerConfig


class TimeSeriesAnalyzerPoint(BaseModel):
    signal_key: str
    timestamp: str
    timestamp_ms: float
    value: float


class TimeSeriesAnalyzerPointsResponse(BaseModel):
    points: list[TimeSeriesAnalyzerPoint]
    total_rows: int
    mapped: int
    skipped: int
    config: TimeSeriesAnalyzerConfig
