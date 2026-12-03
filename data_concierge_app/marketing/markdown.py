"""Markdown report formatters for marketing outputs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any


def format_rss_analysis_markdown(output: dict[str, Any]) -> str:
    metadata = output.get("metadata", {})
    name = metadata.get("name", "rss-analysis")
    now = datetime.now(UTC).isoformat(timespec="seconds")
    lines = [
        f"# RSS Analysis Report: {name}",
        f"Generated: {now}",
        "",
    ]

    summary = output.get("summary", "")
    if summary:
        lines.extend(["## Summary", "", summary, ""])

    relevant = output.get("relevant_items", [])
    if relevant:
        lines.append(f"## Relevant Items ({len(relevant)})")
        lines.append("")
        for i, item in enumerate(relevant, 1):
            title = item.get("title", f"Item {i}")
            score = item.get("relevance_score", 0)
            lines.append(f"### {i}. {title} (score: {score})")
            lines.append("")
            for key in ("link", "source_name", "reasoning", "key_takeaway"):
                if item.get(key):
                    lines.append(f"- **{key}:** {item[key]}")
            action = item.get("action")
            if action and isinstance(action, dict):
                lines.append(f"- **draft:** {action.get('content', '')}")
            lines.extend(["", "- [ ] Done", ""])

    if len(lines) <= 3:
        lines.append("_No structured results to display._")
    return "\n".join(lines)


def format_lead_gen_markdown(output: dict[str, Any]) -> str:
    metadata = output.get("metadata", {})
    name = metadata.get("name", "lead-gen")
    now = datetime.now(UTC).isoformat(timespec="seconds")
    lines = [
        f"# Lead Gen Report: {name}",
        f"Generated: {now}",
        "",
    ]

    summary = output.get("summary", {})
    if isinstance(summary, dict) and summary.get("key_insights"):
        lines.extend(["## Key Insights", "", summary["key_insights"], ""])
        if summary.get("top_priority_actions"):
            lines.append("## Top Priority Actions")
            lines.append("")
            for action in summary["top_priority_actions"]:
                lines.append(f"- [ ] {action}")
            lines.append("")

    communities = output.get("communities", [])
    for i, comm in enumerate(communities, 1):
        lines.append(f"## Community {i}: {comm.get('name', '')} (score: {comm.get('relevance_score', 0)})")
        lines.append("")
        for key in ("url", "audience_summary", "safety_notes"):
            if comm.get(key):
                lines.append(f"- **{key}:** {comm[key]}")
        lines.append("")
        for j, action in enumerate(comm.get("actions", []), 1):
            draft = action.get("draft", {})
            body = draft.get("body", "") if isinstance(draft, dict) else str(draft)
            label = f"{action.get('type', 'action')} — {action.get('show', '')}"
            if action.get("target_user"):
                label += f" → {action['target_user']}"
            lines.append(f"### Action {j}: {label}")
            lines.append("")
            if action.get("target_url"):
                lines.append(f"- **url:** {action['target_url']}")
            if body:
                lines.append(f"> {body[:500]}")
            lines.extend(["", "- [ ] Done", ""])
        lines.append("")

    if len(lines) <= 3:
        lines.append("_No communities in output._")
    return "\n".join(lines)


def format_markdown_for_output(output: dict[str, Any]) -> str:
    output_type = (output.get("metadata") or {}).get("type", "")
    if output_type == "lead-gen-output":
        return format_lead_gen_markdown(output)
    return format_rss_analysis_markdown(output)
