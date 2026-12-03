"""RSS feed data models."""

from pydantic import BaseModel, Field

from data_concierge_app.marketing.models.common import StrategyMetadata


class RssSource(BaseModel):
    name: str = Field(..., description="Human-readable feed name")
    url: str = Field(..., description="RSS/Atom feed URL")
    max_items: int = Field(10, description="Maximum items to fetch from this feed")


class RssItemSummary(BaseModel):
    source_name: str
    title: str = ""
    link: str = ""
    published: str = ""
    summary: str = ""


class RssItemAction(BaseModel):
    type: str
    content: str


class RssItemAnalysis(BaseModel):
    title: str
    link: str = ""
    source_name: str = ""
    relevance_score: float = Field(default=0.0, ge=0.0, le=100.0)
    reasoning: str = ""
    key_takeaway: str = ""
    action: RssItemAction | None = None


class RssFeedAnalysisLlmResponse(BaseModel):
    summary: str = ""
    relevant_items: list[RssItemAnalysis] = Field(default_factory=list)


class RssAnalysisOutput(BaseModel):
    metadata: StrategyMetadata
    analysis_goal: str
    total_items_fetched: int = 0
    relevant_items: list[RssItemAnalysis] = Field(default_factory=list)
    summary: str = ""
