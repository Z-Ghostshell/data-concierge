from __future__ import annotations

import pytest
import yaml

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.artifact_io import write_yaml_artifact
from data_concierge_app.nodes.sink.marketing_yaml import MarketingYamlSinkNode


def test_write_yaml_artifact_local(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from data_concierge_app.settings import get_settings

    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(tmp_path))
    monkeypatch.setenv("ARTIFACT_STORAGE", "local")
    get_settings.cache_clear()

    data = {"metadata": {"name": "out", "type": "rss-analysis-output"}, "summary": "hi"}
    path = write_yaml_artifact("bronze/marketing/test", "result.yaml", data)
    written = yaml.safe_load(open(path, encoding="utf-8"))
    assert written["summary"] == "hi"


@pytest.mark.asyncio
async def test_marketing_yaml_sink_node(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from data_concierge_app.settings import get_settings

    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(tmp_path))
    monkeypatch.setenv("ARTIFACT_STORAGE", "local")
    get_settings.cache_clear()

    ctx = RunContext(
        run_id="run-abc12345",
        pipeline_id="p1",
        pipeline_name="rss_content_analysis",
        params={"output_basename": "my-report"},
    )
    node = MarketingYamlSinkNode()
    node.params = {"prefix": "bronze/marketing/rss_content_analysis"}
    output = {"metadata": {"name": "x-output", "type": "rss-analysis-output"}, "summary": "ok"}
    result = await node.execute(ctx, {"output": output})
    assert result["filename"] == "my-report.yaml"
    assert "my-report.yaml" in result["yaml_path"]
