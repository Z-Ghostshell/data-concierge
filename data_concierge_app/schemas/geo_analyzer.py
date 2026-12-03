from __future__ import annotations

from pydantic import BaseModel, field_validator


class GeoAnalyzerConfig(BaseModel):
    latitude_path: str = "$.latitude"
    longitude_path: str = "$.longitude"
    label_path: str | None = "$.name"
    latitude_feature: str | None = None
    longitude_feature: str | None = None
    label_feature: str | None = None

    @field_validator("latitude_path", "longitude_path")
    @classmethod
    def path_must_be_jsonpath(cls, v: str) -> str:
        if not v.startswith("$."):
            raise ValueError(f"path must start with $. (got {v!r})")
        return v

    @field_validator("label_path")
    @classmethod
    def label_path_optional_jsonpath(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith("$."):
            raise ValueError(f"path must start with $. (got {v!r})")
        return v


class GeoAnalyzerConfigResponse(BaseModel):
    config: GeoAnalyzerConfig


class GeoAnalyzerConfigUpdateRequest(BaseModel):
    config: GeoAnalyzerConfig


class GeoAnalyzerPoint(BaseModel):
    signal_key: str
    lat: float
    lng: float
    label: str | None = None


class GeoAnalyzerPointsResponse(BaseModel):
    points: list[GeoAnalyzerPoint]
    total_rows: int
    mapped: int
    skipped: int
    config: GeoAnalyzerConfig


class FeatureAnalyzerDefinitionResponse(BaseModel):
    id: str
    label: str
    description: str | None = None
