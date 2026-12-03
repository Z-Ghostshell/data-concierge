"""Unified pipeline strategy model."""

from pydantic import Field, model_validator

from data_concierge_app.marketing.models.common import BaseStrategy
from data_concierge_app.marketing.models.lead_gen import LeadGenProduct, TargetPersona
from data_concierge_app.marketing.models.rss import RssSource


class PipelineStrategy(BaseStrategy):
    """Strategy YAML schema; ``metadata.type`` selects required fields."""

    sources: list[RssSource] = Field(default_factory=list)

    prompt_instruction: str | None = None
    action: str | None = None
    target_relevant_items: int | None = None

    product: LeadGenProduct | None = None
    target_personas: list[TargetPersona] = Field(default_factory=list)
    focus: str | None = None
    max_communities: int = 50
    max_actions_per_community: int = 10
    community_batch_size: int = 8

    @model_validator(mode="after")
    def _check_required_by_type(self):
        t = self.metadata.type
        if t == "rss-analysis" and not self.prompt_instruction:
            raise ValueError("rss-analysis requires 'prompt_instruction'")
        if t == "lead-gen":
            if not self.product:
                raise ValueError("lead-gen requires 'product'")
            if not self.target_personas:
                raise ValueError("lead-gen requires 'target_personas'")
        return self


PIPELINE_EXPECTED_STRATEGY_TYPE: dict[str, str] = {
    "rss_content_analysis": "rss-analysis",
    "rss_lead_gen": "lead-gen",
}
