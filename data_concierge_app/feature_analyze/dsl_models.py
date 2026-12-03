"""Feature extraction plan DSL models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

StatName = Literal[
    "count",
    "null_rate",
    "present",
    "min",
    "max",
    "mean",
    "std",
    "p25",
    "p50",
    "p75",
    "zero_rate",
    "cardinality",
    "top1_share",
    "top_values",
    "invalid_rate",
    "outlier_rate",
    "rare_category_rate",
    "is_constant",
]
DtypeName = Literal["float", "int", "string", "bool", "any"]

DEFAULT_STATS: list[StatName] = ["count", "null_rate", "min", "max", "p50"]

# Always computed at analyze time (UI can show/hide columns independently of DSL stats list).
PROFILE_STATS: list[StatName] = [
    "count",
    "null_rate",
    "present",
    "min",
    "max",
    "mean",
    "std",
    "p25",
    "p50",
    "p75",
    "zero_rate",
    "cardinality",
    "top1_share",
    "top_values",
    "invalid_rate",
    "outlier_rate",
    "rare_category_rate",
    "is_constant",
]


class FeatureSpec(BaseModel):
    name: str
    path: str
    dtype: DtypeName = "any"
    stats: list[StatName] = Field(default_factory=lambda: list(DEFAULT_STATS))

    @field_validator("path")
    @classmethod
    def path_must_be_jsonpath(cls, v: str) -> str:
        if not v.startswith("$."):
            raise ValueError(f"feature path must start with $. (got {v!r})")
        return v


class FeatureExtractionPlan(BaseModel):
    version: int = 1
    features: list[FeatureSpec]

    def to_dsl(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    @classmethod
    def from_dsl(cls, data: dict[str, Any]) -> FeatureExtractionPlan:
        return cls.model_validate(data)


class FeaturePlanLlmResponse(BaseModel):
    """Structured LLM output for initial plan generation."""

    features: list[FeatureSpec]

    def to_plan(self) -> FeatureExtractionPlan:
        return FeatureExtractionPlan(version=1, features=self.features)
