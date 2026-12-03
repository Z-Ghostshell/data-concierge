from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import click
import pytest
from click.testing import CliRunner

from data_concierge_app.main import cli
from data_concierge_app.pipeline_load import collect_yaml_paths, preview_yaml_content


def _mock_db_session() -> MagicMock:
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    mock_cm = MagicMock()
    mock_cm.__enter__ = MagicMock(return_value=db)
    mock_cm.__exit__ = MagicMock(return_value=False)
    return mock_cm


def test_collect_yaml_paths_file(tmp_path: Path) -> None:
    f = tmp_path / "one.yaml"
    f.write_text("name: x\nnodes: []\n", encoding="utf-8")
    assert collect_yaml_paths(f) == [f]


def test_collect_yaml_paths_directory(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text("name: a\nnodes: []\n", encoding="utf-8")
    (tmp_path / "b.yml").write_text("name: b\nnodes: []\n", encoding="utf-8")
    (tmp_path / "skip.txt").write_text("nope", encoding="utf-8")
    paths = collect_yaml_paths(tmp_path)
    assert [p.name for p in paths] == ["a.yaml", "b.yml"]


def test_collect_yaml_paths_directory_recursive(tmp_path: Path) -> None:
    nested = tmp_path / "marketing" / "rss"
    nested.mkdir(parents=True)
    (tmp_path / "root.yaml").write_text("name: root\nnodes: []\n", encoding="utf-8")
    (nested / "feed.yaml").write_text("name: feed\nnodes: []\n", encoding="utf-8")
    paths = collect_yaml_paths(tmp_path)
    assert [p.relative_to(tmp_path).as_posix() for p in paths] == [
        "marketing/rss/feed.yaml",
        "root.yaml",
    ]


def test_preview_yaml_content_new_pipeline() -> None:
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    preview = preview_yaml_content(
        db,
        "demo.yaml",
        "name: demo\nnodes:\n  - id: n1\n    type: t\nedges: []\n",
        update=False,
    )
    assert preview["action"] == "create"
    assert preview["pipeline_names"] == ["demo"]


def test_preview_yaml_content_reports_missing_schema_module() -> None:
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    yaml_content = """name: demo
nodes:
  - id: n1
    type: t
edges: []
signal_entity_injections:
  - slug: demo_entity
    display_name: Demo
    entity_type: document
    schema_module: missing_schema_module
"""
    with patch(
        "data_concierge_app.signal_entity_injection.importlib.import_module",
        side_effect=ModuleNotFoundError("No module named 'data_concierge_app.signal_store.schemas.missing_schema_module'"),
    ):
        preview = preview_yaml_content(db, "demo.yaml", yaml_content, update=False)
    assert preview["action"] == "error"
    assert preview["errors"]
    assert "missing_schema_module" in preview["errors"][0]


def test_preview_yaml_content_skip_existing() -> None:
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = "existing-id"
    preview = preview_yaml_content(
        db,
        "demo.yaml",
        "name: demo\nnodes:\n  - id: n1\n    type: t\nedges: []\n",
        update=False,
    )
    assert preview["action"] == "skip"


def test_collect_yaml_paths_empty_dir(tmp_path: Path) -> None:
    with pytest.raises(click.ClickException, match="No .yaml"):
        collect_yaml_paths(tmp_path)


def test_pipeline_load_dir_requires_confirm_flag(tmp_path: Path) -> None:
    (tmp_path / "demo.yaml").write_text(
        "name: demo\nnodes:\n  - id: n1\n    type: t\nedges: []\n",
        encoding="utf-8",
    )
    runner = CliRunner()
    with patch(
        "data_concierge_app.database.connection.get_db_session",
        return_value=_mock_db_session(),
    ):
        result = runner.invoke(
            cli,
            ["pipeline", "load", str(tmp_path)],
            input="n\n",
        )
    assert result.exit_code == 0
    assert "Confirm each file" in result.output
    assert "Skipped demo.yaml" in result.output


def test_pipeline_load_dir_confirm_skips_prompt(tmp_path: Path) -> None:
    (tmp_path / "demo.yaml").write_text(
        "name: demo2\nnodes:\n  - id: n1\n    type: crawler.guided_extract\nedges: []\n",
        encoding="utf-8",
    )
    runner = CliRunner()
    with (
        patch(
            "data_concierge_app.database.connection.get_db_session",
            return_value=_mock_db_session(),
        ),
        patch(
            "data_concierge_app.pipeline_load.load_pipeline",
            return_value=(MagicMock(), "created"),
        ),
    ):
        result = runner.invoke(cli, ["pipeline", "load", str(tmp_path), "--confirm"])
    assert result.exit_code == 0
    assert "Found 1 pipeline" in result.output
    assert "Confirm each file" not in result.output
