"""Sink node: write marketing pipeline output as YAML."""

from __future__ import annotations

import logging
from typing import Any

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.artifact_io import output_filename, write_yaml_artifact
from data_concierge_app.nodes.base import BaseNode

logger = logging.getLogger(__name__)


class MarketingYamlSinkNode(BaseNode):
    """Serialize marketing analyze output to YAML under the artifact root."""

    node_type = "sink.marketing_yaml"

    async def execute(self, ctx: RunContext, inputs: dict[str, Any]) -> dict[str, Any]:
        output = inputs.get("output")
        if not output:
            raise ValueError("sink.marketing_yaml requires 'output' input from analyze node")

        prefix = self.params.get("prefix", f"bronze/marketing/{ctx.pipeline_name}")
        basename = ctx.params.get("output_basename")
        filename_param = self.params.get("filename")
        if filename_param:
            filename = str(ctx.resolve_template(filename_param))
        else:
            filename = output_filename(output, str(basename) if basename else None)

        path = write_yaml_artifact(prefix, filename, output)
        logger.info("Marketing YAML written: %s", path)
        return {"yaml_path": path, "filename": filename}
