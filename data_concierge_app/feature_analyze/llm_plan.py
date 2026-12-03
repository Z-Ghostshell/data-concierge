"""LLM-backed feature extraction plan generation."""

from __future__ import annotations

import json
from typing import Any

from data_concierge_app.feature_analyze.dsl_models import FeatureExtractionPlan, FeaturePlanLlmResponse
from data_concierge_app.marketing.llm import call_marketing_llm
from data_concierge_app.settings import get_settings


def build_plan_prompt(
    samples: list[dict[str, Any]],
    *,
    payload_schema: dict[str, Any] | None = None,
    signal_slug: str = "",
    plan_prompt_suffix: str | None = None,
) -> str:
    sample_json = json.dumps(samples[:20], indent=2, default=str)
    schema_block = ""
    if payload_schema:
        schema_block = f"\nCatalog payload_schema hint:\n{json.dumps(payload_schema, indent=2)}\n"
    suffix_block = ""
    if plan_prompt_suffix and plan_prompt_suffix.strip():
        suffix_block = f"\n\nAdditional instructions from the operator:\n{plan_prompt_suffix.strip()}\n"
    return f"""You are a JSON feature analyzer for signal entity "{signal_slug}".

Given sample JSON documents from a signal store, produce a feature extraction plan.

Rules:
- Each feature needs: name (snake_case), path (JSONPath starting with $.), dtype (float|int|string|bool|any), stats list.
- Prefer top-level normalized fields when present; include useful nested raw.* fields.
- stats may include: count, null_rate, present, min, max, mean, std, p25, p50, p75, zero_rate,
  cardinality, top1_share, top_values, invalid_rate, outlier_rate, rare_category_rate, is_constant.
- The analyzer always computes the full profile at run time; the stats list documents intent for numeric vs categorical fields.
- Use numeric stats (min, max, mean, std, percentiles, zero_rate, outlier_rate) only for numeric dtypes.
- Aim for 5-25 features that are useful for ML / analytics.

{schema_block}
Sample documents (up to 20):
{sample_json}{suffix_block}"""


async def generate_plan_via_llm(
    samples: list[dict[str, Any]],
    *,
    signal_slug: str = "",
    payload_schema: dict[str, Any] | None = None,
    plan_prompt_suffix: str | None = None,
) -> FeatureExtractionPlan:
    settings = get_settings()
    model_id = getattr(settings, "ANALYZER_LLM_MODEL", None) or settings.MARKETING_LLM_MODEL

    prompt = build_plan_prompt(
        samples,
        payload_schema=payload_schema,
        signal_slug=signal_slug,
        plan_prompt_suffix=plan_prompt_suffix,
    )
    messages = [
        {"role": "system", "content": "You are a data engineer. Respond with valid JSON only."},
        {"role": "user", "content": prompt},
    ]
    llm_response = await call_marketing_llm(
        messages,
        FeaturePlanLlmResponse,
        model_id=model_id,
        temperature=0.2,
    )
    return llm_response.to_plan()
