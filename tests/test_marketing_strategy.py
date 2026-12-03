from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from data_concierge_app.engine.context import RunContext
from data_concierge_app.marketing.strategy import resolve_strategy, resolve_strategy_path


def test_resolve_strategy_path_project_relative(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    f = tmp_path / "strategy.yaml"
    f.write_text("name: x\n", encoding="utf-8")
    assert resolve_strategy_path(str(f)) == f.resolve()


def test_resolve_strategy_inline_rss_analysis() -> None:
    ctx = RunContext(
        run_id="r1",
        pipeline_id="p1",
        pipeline_name="rss_content_analysis",
        params={
            "sources": [{"name": "Feed", "url": "https://example.com/feed.rss", "max_items": 5}],
            "prompt_instruction": "Find pain points",
            "metadata": {"name": "test-strategy", "type": "rss-analysis"},
        },
    )
    strategy = resolve_strategy(ctx)
    assert strategy.metadata.type == "rss-analysis"
    assert strategy.prompt_instruction == "Find pain points"
    assert len(strategy.sources) == 1


def test_resolve_strategy_path_wins_over_inline(tmp_path: Path) -> None:
    strategy_file = tmp_path / "from_file.yaml"
    strategy_file.write_text(
        yaml.safe_dump(
            {
                "metadata": {"name": "file-strategy", "type": "rss-analysis"},
                "sources": [{"name": "F", "url": "https://example.com/f.rss"}],
                "prompt_instruction": "From file",
            }
        ),
        encoding="utf-8",
    )
    ctx = RunContext(
        run_id="r1",
        pipeline_id="p1",
        pipeline_name="rss_content_analysis",
        params={
            "strategy_path": str(strategy_file),
            "prompt_instruction": "Ignored inline",
            "sources": [{"name": "Inline", "url": "https://example.com/i.rss"}],
        },
    )
    strategy = resolve_strategy(ctx)
    assert strategy.prompt_instruction == "From file"


def test_resolve_strategy_requires_sources_without_path() -> None:
    ctx = RunContext(
        run_id="r1",
        pipeline_id="p1",
        pipeline_name="rss_content_analysis",
        params={"prompt_instruction": "x", "metadata": {"name": "t", "type": "rss-analysis"}},
    )
    with pytest.raises(ValueError, match="sources"):
        resolve_strategy(ctx)


def test_resolve_strategy_type_mismatch() -> None:
    ctx = RunContext(
        run_id="r1",
        pipeline_id="p1",
        pipeline_name="rss_content_analysis",
        params={
            "sources": [{"name": "F", "url": "https://example.com/f.rss"}],
            "prompt_instruction": "x",
            "metadata": {"name": "t", "type": "lead-gen"},
        },
    )
    with pytest.raises(ValueError, match="does not match"):
        resolve_strategy(ctx)
