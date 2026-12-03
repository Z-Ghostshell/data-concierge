"""Markdown checklist report for marketing outputs."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.artifact_io import write_text_artifact
from data_concierge_app.marketing.markdown import format_markdown_for_output
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class MarketingMarkdownReportNode(BaseNode):
    """Write a sibling Markdown checklist from marketing analyze output."""

    node_type = "marketing.markdown_report"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        output = inputs.get("output")
        if not output:
            raise ValueError("marketing.markdown_report requires 'output' input")

        prefix = self.params.get("prefix", f"bronze/marketing/{ctx.pipeline_name}")
        yaml_path_hint = inputs.get("yaml_path") or self.params.get("yaml_path")

        if yaml_path_hint:
            md_name = Path(str(yaml_path_hint)).with_suffix(".md").name
        else:
            meta_name = (output.get("metadata") or {}).get("name", "marketing-output")
            basename = ctx.params.get("output_basename")
            if basename:
                md_name = f"{str(basename).rsplit('.', 1)[0]}.md"
            else:
                md_name = f"{meta_name}.md"

        content = format_markdown_for_output(output)
        path = write_text_artifact(prefix, md_name, content, content_type="text/markdown")
        logger.info("Marketing markdown written: %s", path)
        return {"markdown_path": path, "filename": md_name}
