"""Assemble final marketing output models from LLM responses."""

from __future__ import annotations

from typing import Any

from data_concierge_app.marketing.helpers import llm_result_to_dict, make_output_metadata
from data_concierge_app.marketing.models.lead_gen import (
    ActionDraft,
    CommunityLead,
    LeadGenOutput,
    LeadGenSummary,
    PlannedAction,
)
from data_concierge_app.marketing.models.rss import (
    RssAnalysisOutput,
    RssFeedAnalysisLlmResponse,
    RssItemAction,
    RssItemAnalysis,
    RssItemSummary,
)
from data_concierge_app.marketing.models.strategy import PipelineStrategy


def assemble_rss_analysis_output(
    strategy: PipelineStrategy,
    items: list[RssItemSummary],
    llm_response: RssFeedAnalysisLlmResponse | dict[str, Any],
) -> RssAnalysisOutput:
    data = llm_result_to_dict(llm_response)
    raw_items = list(data.get("relevant_items", []))
    relevant: list[RssItemAnalysis] = []
    for item_data in raw_items:
        row = dict(item_data)
        action_data = row.pop("action", None)
        item = RssItemAnalysis(**row)
        if action_data and isinstance(action_data, dict):
            item.action = RssItemAction(**action_data)
        relevant.append(item)
    relevant.sort(key=lambda x: x.relevance_score, reverse=True)

    return RssAnalysisOutput(
        metadata=make_output_metadata(strategy, type_suffix="rss-analysis-output"),
        analysis_goal=strategy.prompt_instruction or "",
        total_items_fetched=len(items),
        relevant_items=relevant,
        summary=data.get("summary", ""),
    )


def assemble_lead_gen_output(
    strategy: PipelineStrategy,
    items: list[RssItemSummary],
    llm_response: Any,
) -> LeadGenOutput:
    data = llm_result_to_dict(llm_response)
    communities: list[CommunityLead] = []
    for c in data.get("communities", []):
        actions: list[PlannedAction] = []
        for a in c.get("actions", []):
            draft_data = a.get("draft", {})
            if isinstance(draft_data, str):
                draft_data = {"body": draft_data}
            if "body" not in draft_data:
                draft_data["body"] = draft_data.get("content", "(no body)")
            actions.append(
                PlannedAction(
                    type=a.get("type", "new_post"),
                    priority=a.get("priority", "medium"),
                    show=a.get("show", ""),
                    target_persona=a.get("target_persona", 1),
                    target_url=a.get("target_url"),
                    target_user=a.get("target_user"),
                    draft=ActionDraft(title=draft_data.get("title"), body=draft_data["body"]),
                    rationale=a.get("rationale", ""),
                )
            )

        communities.append(
            CommunityLead(
                name=c.get("name", ""),
                platform=c.get("platform", "reddit"),
                url=c.get("url", ""),
                relevance_score=c.get("relevance_score", 0),
                estimated_reach=c.get("estimated_reach", 0),
                shows_discussed=c.get("shows_discussed", []),
                personas_present=c.get("personas_present", []),
                audience_summary=c.get("audience_summary", ""),
                safety_notes=c.get("safety_notes", ""),
                discovered_by=c.get("discovered_by", "observed"),
                actions=actions,
            )
        )

    communities.sort(key=lambda x: x.relevance_score, reverse=True)
    communities = communities[: strategy.max_communities]

    total_actions = sum(len(c.actions) for c in communities)
    actions_by_type: dict[str, int] = {}
    actions_by_show: dict[str, int] = {}
    high_priority: list[str] = []
    for c in communities:
        for a in c.actions:
            actions_by_type[a.type] = actions_by_type.get(a.type, 0) + 1
            actions_by_show[a.show] = actions_by_show.get(a.show, 0) + 1
            if a.priority == "high":
                label = f"[{a.type}] {c.name} — {a.show}"
                if a.target_user:
                    label += f" → {a.target_user}"
                high_priority.append(label)

    return LeadGenOutput(
        metadata=make_output_metadata(strategy, type_suffix="lead-gen-output"),
        product=strategy.product,
        total_items_fetched=len(items),
        communities=communities,
        summary=LeadGenSummary(
            total_communities=len(communities),
            total_actions=total_actions,
            actions_by_type=actions_by_type,
            actions_by_show=actions_by_show,
            top_priority_actions=high_priority[:10],
            key_insights=(f"Discovered {len(communities)} communities with {total_actions} planned actions."),
        ),
    )
