"""Aggregate feature statistics over sampled payloads."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

from data_concierge_app.feature_analyze.dsl_models import (
    PROFILE_STATS,
    DtypeName,
    FeatureExtractionPlan,
    FeatureSpec,
    StatName,
)
from data_concierge_app.feature_analyze.jsonpath_extract import extract_value

RARE_CATEGORY_MAX_COUNT = 2


def _is_null(value: Any) -> bool:
    return value is None


def _coerce_numeric(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return float(int(value))
    if isinstance(value, int | float) and not isinstance(value, bool):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        return float(value)
    return None


def _percentile(sorted_vals: list[float], p: float) -> float | None:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def _jsonable_key(value: Any) -> str:
    if isinstance(value, dict | list):
        import json

        return json.dumps(value, sort_keys=True, default=str)
    return str(value)


def _value_matches_dtype(value: Any, dtype: DtypeName) -> bool:
    if _is_null(value):
        return True
    if dtype in ("float", "int"):
        return _coerce_numeric(value) is not None
    if dtype == "bool":
        return isinstance(value, bool)
    if dtype == "string":
        return isinstance(value, str | int | float | bool) and not isinstance(value, dict | list)
    return True


def _numeric_present(values: list[Any]) -> list[float]:
    nums: list[float] = []
    for v in values:
        if _is_null(v):
            continue
        n = _coerce_numeric(v)
        if n is not None:
            nums.append(n)
    return nums


def _stats_to_compute(spec: FeatureSpec) -> list[StatName]:
    merged: list[StatName] = []
    seen: set[str] = set()
    for name in [*spec.stats, *PROFILE_STATS]:
        if name not in seen:
            seen.add(name)
            merged.append(name)
    return merged


def compute_field_stats(values: list[Any], spec: FeatureSpec) -> dict[str, Any]:
    n = len(values)
    nulls = sum(1 for v in values if _is_null(v))
    present_n = n - nulls
    out: dict[str, Any] = {
        "path": spec.path,
        "dtype": spec.dtype,
    }

    nums = _numeric_present(values)
    sorted_nums = sorted(nums) if nums else []
    present_non_null = [v for v in values if not _is_null(v)]
    value_counts = Counter(_jsonable_key(v) for v in present_non_null)

    for stat in _stats_to_compute(spec):
        if stat == "count":
            out["count"] = n
        elif stat == "null_rate":
            out["null_rate"] = round(nulls / n, 4) if n else 0.0
        elif stat == "present":
            out["present"] = present_n
        elif stat == "cardinality":
            out["cardinality"] = len(value_counts)
        elif stat == "top_values":
            out["top_values"] = [{"value": k, "count": c} for k, c in value_counts.most_common(5)]
        elif stat == "top1_share":
            if present_n == 0 or not value_counts:
                out["top1_share"] = None
            else:
                top_count = value_counts.most_common(1)[0][1]
                out["top1_share"] = round(top_count / present_n, 4)
        elif stat == "is_constant":
            out["is_constant"] = present_n > 0 and len(value_counts) <= 1
        elif stat == "invalid_rate":
            invalid = sum(1 for v in values if not _is_null(v) and not _value_matches_dtype(v, spec.dtype))
            out["invalid_rate"] = round(invalid / n, 4) if n else 0.0
        elif stat == "zero_rate":
            if not nums:
                out["zero_rate"] = None
            else:
                zeros = sum(1 for x in nums if x == 0.0)
                out["zero_rate"] = round(zeros / len(nums), 4)
        elif stat == "rare_category_rate":
            if present_n == 0:
                out["rare_category_rate"] = None
            else:
                rare_rows = sum(c for c in value_counts.values() if c <= RARE_CATEGORY_MAX_COUNT)
                out["rare_category_rate"] = round(rare_rows / present_n, 4)
        elif stat == "outlier_rate":
            if len(sorted_nums) < 4:
                out["outlier_rate"] = None
            else:
                q1 = _percentile(sorted_nums, 0.25)
                q3 = _percentile(sorted_nums, 0.75)
                if q1 is None or q3 is None:
                    out["outlier_rate"] = None
                else:
                    iqr = q3 - q1
                    lo = q1 - 1.5 * iqr
                    hi = q3 + 1.5 * iqr
                    outliers = sum(1 for x in sorted_nums if x < lo or x > hi)
                    out["outlier_rate"] = round(outliers / len(sorted_nums), 4)
        elif stat in ("min", "max", "mean", "std", "p25", "p50", "p75"):
            if not nums:
                out[stat] = None
                continue
            if stat == "min":
                out["min"] = sorted_nums[0]
            elif stat == "max":
                out["max"] = sorted_nums[-1]
            elif stat == "mean":
                out["mean"] = round(sum(nums) / len(nums), 6)
            elif stat == "std":
                if len(nums) < 2:
                    out["std"] = 0.0
                else:
                    mean = sum(nums) / len(nums)
                    var = sum((x - mean) ** 2 for x in nums) / (len(nums) - 1)
                    out["std"] = round(math.sqrt(var), 6)
            elif stat == "p25":
                out["p25"] = _percentile(sorted_nums, 0.25)
            elif stat == "p50":
                out["p50"] = _percentile(sorted_nums, 0.5)
            elif stat == "p75":
                out["p75"] = _percentile(sorted_nums, 0.75)
    return out


def compute_statistics(payloads: list[dict[str, Any]], plan: FeatureExtractionPlan) -> dict[str, Any]:
    """Return statistics dict keyed by feature name."""
    stats: dict[str, Any] = {}
    for spec in plan.features:
        values = [extract_value(p, spec.path) for p in payloads]
        stats[spec.name] = compute_field_stats(values, spec)
    return stats


def infer_dtype(value: Any) -> DtypeName:
    if value is None:
        return "any"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int) and not isinstance(value, bool):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        return "string"
    return "any"
