"""Marketing Pydantic models."""

from data_concierge_app.marketing.models.common import AIConfig, BaseStrategy, StrategyMetadata
from data_concierge_app.marketing.models.lead_gen import (
    ActionDraft,
    CommunityLead,
    LeadGenLlmResponse,
    LeadGenOutput,
    LeadGenProduct,
    LeadGenSummary,
    PlannedAction,
    TargetPersona,
    TargetShow,
)
from data_concierge_app.marketing.models.rss import (
    RssAnalysisOutput,
    RssFeedAnalysisLlmResponse,
    RssItemAction,
    RssItemAnalysis,
    RssItemSummary,
    RssSource,
)
from data_concierge_app.marketing.models.strategy import PIPELINE_EXPECTED_STRATEGY_TYPE, PipelineStrategy

__all__ = [
    "AIConfig",
    "ActionDraft",
    "BaseStrategy",
    "CommunityLead",
    "LeadGenLlmResponse",
    "LeadGenOutput",
    "LeadGenProduct",
    "LeadGenSummary",
    "PIPELINE_EXPECTED_STRATEGY_TYPE",
    "PipelineStrategy",
    "PlannedAction",
    "RssAnalysisOutput",
    "RssFeedAnalysisLlmResponse",
    "RssItemAction",
    "RssItemAnalysis",
    "RssItemSummary",
    "RssSource",
    "StrategyMetadata",
    "TargetPersona",
    "TargetShow",
]
