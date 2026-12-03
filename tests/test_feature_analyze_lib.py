from __future__ import annotations

import pytest

from data_concierge_app.feature_analyze.dsl_models import FeatureExtractionPlan, FeatureSpec
from data_concierge_app.feature_analyze.jsonpath_extract import extract_value
from data_concierge_app.feature_analyze.llm_plan import build_plan_prompt
from data_concierge_app.feature_analyze.stats import compute_statistics
from data_concierge_app.feature_analyze.validate_samples import (
    MixedShapeError,
    format_mixed_shape_report,
    mixed_shape_http_detail,
    validate_plan_against_samples,
)

WEATHER_SAMPLE = {
    "temp_max_c": 33.9,
    "temp_min_c": 25.6,
    "weather_code": 95,
    "raw": {"weathercode": 95, "precipitation_sum": 54},
}


def test_build_plan_prompt_includes_suffix() -> None:
    prompt = build_plan_prompt(
        [WEATHER_SAMPLE],
        signal_slug="weather",
        plan_prompt_suffix="Focus on precipitation fields only.",
    )
    assert "Additional instructions from the operator:" in prompt
    assert "Focus on precipitation fields only." in prompt


def test_build_plan_prompt_omits_empty_suffix() -> None:
    prompt = build_plan_prompt([WEATHER_SAMPLE], signal_slug="weather", plan_prompt_suffix="  ")
    assert "Additional instructions from the operator:" not in prompt


def test_jsonpath_extract_nested() -> None:
    assert extract_value(WEATHER_SAMPLE, "$.temp_max_c") == 33.9
    assert extract_value(WEATHER_SAMPLE, "$.raw.weathercode") == 95
    assert extract_value(WEATHER_SAMPLE, "$.missing") is None


def test_compute_statistics() -> None:
    plan = FeatureExtractionPlan(
        version=1,
        features=[
            FeatureSpec(
                name="temp_max_c",
                path="$.temp_max_c",
                dtype="float",
                stats=["count", "null_rate", "min", "max"],
            ),
            FeatureSpec(
                name="weather_code",
                path="$.weather_code",
                dtype="int",
                stats=["count", "cardinality"],
            ),
        ],
    )
    stats = compute_statistics([WEATHER_SAMPLE, WEATHER_SAMPLE], plan)
    assert stats["temp_max_c"]["count"] == 2
    assert stats["temp_max_c"]["min"] == 33.9
    assert stats["temp_max_c"]["mean"] == 33.9
    assert stats["weather_code"]["cardinality"] == 1
    assert stats["weather_code"]["top1_share"] == 1.0
    assert stats["weather_code"]["is_constant"] is True


def test_extended_profile_stats_on_null_feature() -> None:
    plan = FeatureExtractionPlan(
        version=1,
        features=[FeatureSpec(name="missing", path="$.missing", dtype="float")],
    )
    stats = compute_statistics([{}, {}], plan)
    assert stats["missing"]["null_rate"] == 1.0
    assert stats["missing"]["present"] == 0
    assert stats["missing"]["mean"] is None


def test_mixed_shape_raises() -> None:
    plan = FeatureExtractionPlan(
        version=1,
        features=[
            FeatureSpec(name="a", path="$.only_in_one", dtype="any"),
        ],
    )
    payloads = [{"only_in_one": 1}, {}, {}, {}, {}]
    with pytest.raises(MixedShapeError) as exc_info:
        validate_plan_against_samples(payloads, plan, threshold=0.2)

    exc = exc_info.value
    assert exc.report["kind"] == "mixed_shape"
    assert exc.report["features"][0]["name"] == "a"
    assert exc.report["features"][0]["path"] == "$.only_in_one"
    assert exc.report["summary"]["bad_rows"] == 4
    assert exc.report["summary"]["total_rows"] == 5
    assert len(exc.report["next_steps"]) >= 1
    assert "a" in str(exc)
    assert "Next steps" in str(exc)
    assert "<!-- mixed_shape:v1 -->" in str(exc)

    http_detail = mixed_shape_http_detail(exc)
    assert http_detail["kind"] == "mixed_shape"
    assert http_detail["features"][0]["miss_rate"] == 0.8

    formatted = format_mixed_shape_report(exc.report)
    assert "only_in_one" in formatted
    assert "Sample bad rows" in formatted
