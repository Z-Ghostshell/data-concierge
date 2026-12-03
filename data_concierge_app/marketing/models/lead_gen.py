"""Lead generation data models."""

from pydantic import BaseModel, Field

from data_concierge_app.marketing.models.common import StrategyMetadata


class TargetShow(BaseModel):
    title: str
    genre: str = ""
    youtube_playlist: str | None = None


class TargetPersona(BaseModel):
    id: int = Field(..., description="Persona identifier (1-based)")
    name: str
    description: str = ""


class LeadGenProduct(BaseModel):
    name: str
    description: str = ""
    partner: str | None = None
    key_features: list[str] = Field(default_factory=list)
    website: str | None = None
    shows: list[TargetShow] = Field(default_factory=list)


class ActionDraft(BaseModel):
    title: str | None = None
    body: str


class PlannedAction(BaseModel):
    type: str
    priority: str = "medium"
    show: str
    target_persona: int
    target_url: str | None = None
    target_user: str | None = None
    draft: ActionDraft
    rationale: str = ""


class CommunityLead(BaseModel):
    name: str
    platform: str = "reddit"
    url: str = ""
    relevance_score: float = Field(default=0.0, ge=0.0, le=100.0)
    estimated_reach: int = 0
    shows_discussed: list[str] = Field(default_factory=list)
    personas_present: list[int] = Field(default_factory=list)
    audience_summary: str = ""
    safety_notes: str = ""
    discovered_by: str = "observed"
    actions: list[PlannedAction] = Field(default_factory=list)


class LeadGenLlmResponse(BaseModel):
    communities: list[CommunityLead] = Field(default_factory=list)


class LeadGenSummary(BaseModel):
    total_communities: int = 0
    total_actions: int = 0
    actions_by_type: dict[str, int] = Field(default_factory=dict)
    actions_by_show: dict[str, int] = Field(default_factory=dict)
    top_priority_actions: list[str] = Field(default_factory=list)
    key_insights: str = ""


class LeadGenOutput(BaseModel):
    metadata: StrategyMetadata
    product: LeadGenProduct
    total_items_fetched: int = 0
    communities: list[CommunityLead] = Field(default_factory=list)
    summary: LeadGenSummary = Field(default_factory=LeadGenSummary)
