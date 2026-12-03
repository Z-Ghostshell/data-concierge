"""LLM prompt builders for marketing pipelines."""

# ruff: noqa: E501
from __future__ import annotations

from data_concierge_app.marketing.models.rss import RssItemSummary
from data_concierge_app.marketing.models.strategy import PipelineStrategy


def build_rss_analysis_prompt(strategy: PipelineStrategy, items: list[RssItemSummary]) -> str:
    prompt = (
        f"ANALYSIS INSTRUCTIONS:\n{strategy.prompt_instruction}\n\nRSS ITEMS TO ANALYZE ({len(items)} items from {len(strategy.sources)} sources):\n"
    )

    for i, item in enumerate(items, 1):
        summary = item.summary if item.summary else "(no summary)"
        prompt += (
            f"\n---\nItem #{i}:\n- Source: {item.source_name}\n"
            f"- Title: {item.title}\n- Link: {item.link}\n"
            f"- Published: {item.published}\n- Summary: {summary}\n"
        )

    target_hint = ""
    if strategy.target_relevant_items:
        target_hint = f"Aim to surface approximately {strategy.target_relevant_items} relevant items.\n"

    action_instruction = ""
    action_json_field = ""
    if strategy.action:
        action_instruction = (
            f"\nACTION REQUIREMENT:\nFor EVERY relevant item, generate a ready-to-post action.\n"
            f"Action instruction: {strategy.action}\n"
            f"The action must feel authentic and human-written.\n"
        )
        action_json_field = ',\n      "action": {\n        "type": "comment",\n        "content": "The ready-to-post reply text"\n      }'

    prompt += f"""
TASK:
Analyze all {len(items)} RSS items above according to the ANALYSIS INSTRUCTIONS.
{target_hint}
For each item that has ANY relevance (score >= 30), include it in relevant_items.
Keep reasoning and key_takeaway concise (1-2 sentences each).
{action_instruction}
OUTPUT FORMAT (strict JSON — summary MUST be present):
{{
  "summary": "Thorough synthesis of all findings.",
  "relevant_items": [
    {{
      "title": "item title",
      "link": "item url",
      "source_name": "feed name",
      "relevance_score": 0-100,
      "reasoning": "concise relevance explanation",
      "key_takeaway": "main insight"{action_json_field}
    }}
  ]
}}

Analyze now:"""
    return prompt


def _product_context(strategy: PipelineStrategy) -> str:
    p = strategy.product
    show_lines = []
    for i, s in enumerate(p.shows):
        line = f"  {i + 1}. {s.title} — {s.genre}"
        if s.youtube_playlist:
            line += f"\n     YouTube: {s.youtube_playlist}"
        show_lines.append(line)
    shows = "\n".join(show_lines)
    features = "\n".join(f"  - {f}" for f in p.key_features)
    partner = f"\nPartner: {p.partner}" if p.partner else ""
    website = f"\nWebsite: {p.website}" if p.website else ""
    return f"PRODUCT: {p.name}\n{p.description}{partner}{website}\n\nSHOWS:\n{shows}\n\nKEY FEATURES:\n{features}"


def _personas_context(strategy: PipelineStrategy) -> str:
    lines = [f"  {p.id}. **{p.name}** — {p.description}" for p in strategy.target_personas]
    return "TARGET PERSONAS (priority order):\n" + "\n".join(lines)


def build_lead_gen_prompt(strategy: PipelineStrategy, items: list[RssItemSummary]) -> str:
    items_block = ""
    for i, item in enumerate(items, 1):
        summary = item.summary[:300] if item.summary else "(none)"
        items_block += (
            f"---\nItem #{i}:\n- Source: {item.source_name}\n"
            f"- Title: {item.title}\n- Link: {item.link}\n"
            f"- Published: {item.published}\n- Summary: {summary}\n"
        )

    focus_block = ""
    if strategy.focus:
        focus_block = f"\nFOCUS INSTRUCTION:\n{strategy.focus}\n"

    action_types = "new_post, comment_reply, seed_discussion, cross_post, influencer_outreach"
    task_body = f"""Step 1: Identify every unique community in the RSS data and suggest additional ones.
Step 2: For each community (up to {strategy.max_communities}), generate up to {strategy.max_actions_per_community} concrete actions.

Action types: {action_types}."""

    if strategy.focus:
        task_body = f"""Step 1: Scan the RSS data for threads/comments where users are asking about or seeking
        the kind of resource described in FOCUS INSTRUCTION.
Step 2: For each matching thread, generate a comment_reply action with a ready-to-post helpful reply.
        Group results by community (up to {strategy.max_communities}), with up to {strategy.max_actions_per_community} actions each.

Prefer action type: comment_reply. Only use other types (new_post, seed_discussion) when no existing thread fits."""

    return f"""{_product_context(strategy)}

{_personas_context(strategy)}
{focus_block}
RSS ITEMS ({len(items)} items from {len(strategy.sources)} sources):
{items_block}

TASK — COMMUNITY DISCOVERY + ACTION GENERATION (single pass)

{task_body}

OUTPUT FORMAT (strict JSON):
{{
  "communities": [
    {{
      "name": "r/example",
      "platform": "reddit",
      "url": "https://www.reddit.com/r/example/",
      "relevance_score": 90,
      "estimated_reach": 150000,
      "shows_discussed": ["Show Title"],
      "personas_present": [1, 2],
      "audience_summary": "...",
      "safety_notes": "...",
      "discovered_by": "observed",
      "actions": [
        {{
          "type": "comment_reply",
          "priority": "high",
          "show": "Show Title",
          "target_persona": 2,
          "target_url": "https://reddit.com/r/example/comments/abc123/...",
          "target_user": "u/someone",
          "draft": {{"title": null, "body": "Hey, I saw you were looking for..."}},
          "rationale": "User explicitly asked for an audiobook version"
        }}
      ]
    }}
  ]
}}
"""
