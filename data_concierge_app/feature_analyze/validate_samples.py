"""Mixed-shape detection for sampled payloads."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from data_concierge_app.feature_analyze.dsl_models import FeatureExtractionPlan
from data_concierge_app.feature_analyze.jsonpath_extract import extract_value

MIXED_SHAPE_THRESHOLD = 0.20
MAX_SAMPLE_FAILURES = 10


class MixedShapeError(ValueError):
    def __init__(
        self,
        message: str,
        *,
        report: dict[str, Any] | None = None,
        failures: list[dict[str, Any]] | None = None,
    ):
        super().__init__(message)
        self.report = report or {}
        self.failures = failures if failures is not None else list(self.report.get("sample_failures", []))

    def __str__(self) -> str:
        if self.report:
            return format_mixed_shape_report(self.report)
        return super().__str__()


def mixed_shape_http_detail(exc: MixedShapeError) -> dict[str, Any]:
    """Structured FastAPI 422 detail body."""
    if exc.report:
        return exc.report
    return {"kind": "mixed_shape", "summary": {"message": str(exc)}}


def _path_root_segment(path: str) -> str | None:
    if not path.startswith("$."):
        return None
    rest = path[2:]
    if not rest:
        return None
    return rest.split(".")[0]


def _top_level_key_rates(payloads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    n = len(payloads)
    if n == 0:
        return []
    counts: Counter[str] = Counter()
    for payload in payloads:
        if isinstance(payload, dict):
            for key in payload:
                counts[key] += 1
    return [{"key": key, "presence_rate": round(count / n, 4), "present_count": count} for key, count in counts.most_common()]


def _row_missing(plan: FeatureExtractionPlan, payload: dict[str, Any]) -> tuple[list[str], list[str]]:
    missing_names: list[str] = []
    missing_paths: list[str] = []
    for spec in plan.features:
        if extract_value(payload, spec.path) is None:
            missing_names.append(spec.name)
            missing_paths.append(spec.path)
    return missing_names, missing_paths


def build_mixed_shape_report(
    payloads: list[dict[str, Any]],
    plan: FeatureExtractionPlan,
    *,
    bad_rows: int,
    threshold: float,
    bad_row_details: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build structured report for a failed mixed-shape validation."""
    n = len(payloads)
    feature_count = len(plan.features)
    miss_counts: dict[str, int] = {spec.name: 0 for spec in plan.features}

    for payload in payloads:
        missing_names, _ = _row_missing(plan, payload)
        for name in missing_names:
            miss_counts[name] += 1

    features = [
        {
            "name": spec.name,
            "path": spec.path,
            "miss_count": miss_counts[spec.name],
            "miss_rate": round(miss_counts[spec.name] / n, 4) if n else 0.0,
        }
        for spec in plan.features
    ]
    features.sort(key=lambda f: (-f["miss_rate"], f["name"]))

    # Worst bad rows first (most missing features), cap for UI
    sorted_failures = sorted(
        bad_row_details,
        key=lambda r: (-len(r.get("missing_features", [])), r.get("row_index", 0)),
    )
    sample_failures = sorted_failures[:MAX_SAMPLE_FAILURES]
    payload_keys = _top_level_key_rates(payloads)

    report: dict[str, Any] = {
        "kind": "mixed_shape",
        "summary": {
            "bad_rows": bad_rows,
            "total_rows": n,
            "bad_row_rate": round(bad_rows / n, 4) if n else 0.0,
            "row_threshold": threshold,
            "per_row_feature_miss_threshold": threshold,
            "feature_count": feature_count,
        },
        "features": features,
        "sample_failures": sample_failures,
        "payload_keys": payload_keys,
        "next_steps": _derive_next_steps(
            features=features,
            bad_rows=bad_rows,
            total_rows=n,
            bad_row_rate=bad_rows / n if n else 0.0,
            threshold=threshold,
            payload_keys=payload_keys,
            plan=plan,
        ),
    }
    return report


def _derive_next_steps(
    *,
    features: list[dict[str, Any]],
    bad_rows: int,
    total_rows: int,
    bad_row_rate: float,
    threshold: float,
    payload_keys: list[dict[str, Any]],
    plan: FeatureExtractionPlan,
) -> list[str]:
    steps: list[str] = []
    if not features:
        steps.append("The plan has no features; add JSONPath features to the DSL or regenerate the plan.")
        return steps

    high_miss = [f for f in features if f["miss_rate"] > threshold]
    dominant = [f for f in features if f["miss_rate"] >= bad_row_rate * 0.9 and f["miss_rate"] > 0]

    if len(high_miss) <= 2 and high_miss:
        names = ", ".join(f["name"] for f in high_miss[:2])
        steps.append(
            f"Edit or remove features with the highest miss rates ({names}) on the Features page, or fix their JSONPaths to match your payload shape."
        )
    elif len(high_miss) > 2:
        steps.append(
            f"{len(high_miss)} features miss on many rows; payloads likely have multiple JSON shapes. "
            "Re-plan with plan_prompt_suffix describing each variant, or narrow key_prefix to one shape family."
        )

    if bad_row_rate > 0 and dominant and len(dominant) <= 3:
        top = dominant[0]
        if abs(top["miss_rate"] - bad_row_rate) < 0.05:
            steps.append(
                f"Feature '{top['name']}' ({top['path']}) is missing on roughly the same fraction of rows as "
                "failed validation; inspect raw payloads in the signal table for rows where this path is absent."
            )

    path_roots = {_path_root_segment(spec.path) for spec in plan.features}
    path_roots.discard(None)
    key_rates = {pk["key"]: pk["presence_rate"] for pk in payload_keys}
    rare_roots = [r for r in path_roots if r in key_rates and key_rates[r] < 0.5]
    if rare_roots:
        roots = ", ".join(f"$.{r}" for r in sorted(rare_roots)[:3])
        steps.append(
            f"Top-level keys used by the plan ({roots}) appear in fewer than half of samples; "
            "check nesting (e.g. $.body.field vs $.field) or split variants into separate plans."
        )

    if 0 < bad_row_rate - threshold < 0.05:
        steps.append(
            "Failure is only slightly above the 20% row threshold; trimming optional features from the DSL "
            "may help, but the durable fix is aligning paths with actual payload shapes."
        )

    if bad_rows > 0 and not steps:
        steps.append(
            f"{bad_rows}/{total_rows} sampled rows miss more than 20% of planned paths. "
            "Review sample_failures below, adjust JSONPaths, or Re-plan with regenerate_plan and operator instructions."
        )

    steps.append("On Signals: run Analyze again after fixing the plan. On Features: use dry-run (Execute) to validate before saving the DSL.")
    return steps[:6]


def format_mixed_shape_report(report: dict[str, Any]) -> str:
    """Human-readable multi-line message for executor DB and CLI."""
    summary = report.get("summary", {})
    bad_rows = summary.get("bad_rows", "?")
    total_rows = summary.get("total_rows", "?")
    bad_row_rate = summary.get("bad_row_rate", 0)
    row_threshold = summary.get("row_threshold", MIXED_SHAPE_THRESHOLD)
    per_row = summary.get("per_row_feature_miss_threshold", row_threshold)

    lines = [
        "Mixed JSON shapes: feature plan does not fit sampled payloads",
        "",
        (
            f"Summary: {bad_rows}/{total_rows} rows ({bad_row_rate:.0%}) are 'bad' "
            f"(each misses >{per_row:.0%} of {summary.get('feature_count', '?')} planned paths); "
            f"limit is >{row_threshold:.0%} bad rows."
        ),
        "",
        "Features by miss rate (worst first):",
    ]

    for feat in report.get("features", [])[:20]:
        lines.append(f"  - {feat['name']}: {feat['path']} — {feat['miss_count']}/{total_rows} rows missing ({feat['miss_rate']:.1%})")
    extra = len(report.get("features", [])) - 20
    if extra > 0:
        lines.append(f"  ... and {extra} more features")

    failures = report.get("sample_failures", [])
    if failures:
        lines.extend(["", "Sample bad rows:"])
        for row in failures:
            missing = row.get("missing_features", [])
            idx = row.get("row_index", "?")
            preview = ", ".join(missing[:8])
            if len(missing) > 8:
                preview += f", ... (+{len(missing) - 8})"
            lines.append(f"  - row {idx}: missing {preview}")

    payload_keys = report.get("payload_keys", [])
    if payload_keys:
        lines.extend(["", "Top-level payload keys (presence in sample):"])
        for pk in payload_keys[:12]:
            lines.append(f"  - {pk['key']}: {pk['present_count']}/{total_rows} ({pk['presence_rate']:.1%})")

    next_steps = report.get("next_steps", [])
    if next_steps:
        lines.extend(["", "Next steps:"])
        for i, step in enumerate(next_steps, 1):
            lines.append(f"  {i}. {step}")

    lines.extend(["", "<!-- mixed_shape:v1 -->", json.dumps(report, separators=(",", ":"))])
    return "\n".join(lines)


def validate_plan_against_samples(
    payloads: list[dict[str, Any]],
    plan: FeatureExtractionPlan,
    *,
    threshold: float = MIXED_SHAPE_THRESHOLD,
) -> None:
    """Raise MixedShapeError if too many rows miss too many feature paths."""
    if not payloads:
        raise MixedShapeError("no payloads to validate", report={"kind": "mixed_shape", "summary": {"message": "no payloads"}})

    n = len(payloads)
    bad_row_details: list[dict[str, Any]] = []
    bad_rows = 0

    for idx, payload in enumerate(payloads):
        if not plan.features:
            continue
        missing_names, missing_paths = _row_missing(plan, payload)
        miss_rate = len(missing_names) / len(plan.features)
        if miss_rate > threshold:
            bad_rows += 1
            bad_row_details.append(
                {
                    "row_index": idx,
                    "missing_features": missing_names,
                    "missing_paths": missing_paths,
                    "row_feature_miss_rate": round(miss_rate, 4),
                }
            )

    if bad_rows / n > threshold:
        report = build_mixed_shape_report(
            payloads,
            plan,
            bad_rows=bad_rows,
            threshold=threshold,
            bad_row_details=bad_row_details,
        )
        short = f"{bad_rows}/{n} rows ({bad_rows / n:.0%}) exceed missing-path threshold {threshold:.0%}"
        raise MixedShapeError(
            short,
            report=report,
            failures=report["sample_failures"],
        )
