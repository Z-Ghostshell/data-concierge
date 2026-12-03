import pytest

from data_concierge_app.artifacts.browser import list_run_artifacts, read_run_artifact


def test_list_and_read_parallel_artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(tmp_path))
    from data_concierge_app.settings import get_settings

    get_settings.cache_clear()

    pid, rid = "pipe-1", "run-1"
    parallel = tmp_path / pid / rid / "parallel"
    parallel.mkdir(parents=True)
    (parallel / "manifest.yaml").write_text("run_id: run-1\n", encoding="utf-8")
    (parallel / "entities").mkdir()
    (parallel / "entities" / "e1.json").write_text('{"title": "x"}', encoding="utf-8")

    listing = list_run_artifacts(pipeline_id=pid, run_id=rid, pipeline_name="p")
    paths = {f.path for f in listing.files}
    assert "parallel/manifest.yaml" in paths
    assert "parallel/entities/e1.json" in paths

    body = read_run_artifact(
        pipeline_id=pid,
        run_id=rid,
        pipeline_name="p",
        relative_path="parallel/entities/e1.json",
    )
    assert '"title"' in body.content


def test_path_traversal_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_LOCAL_ROOT", str(tmp_path))
    from data_concierge_app.settings import get_settings

    get_settings.cache_clear()

    pid, rid = "pipe-1", "run-1"
    (tmp_path / pid / rid / "parallel").mkdir(parents=True)
    (tmp_path / pid / rid / "parallel" / "ok.txt").write_text("ok", encoding="utf-8")

    with pytest.raises((FileNotFoundError, ValueError)):
        read_run_artifact(
            pipeline_id=pid,
            run_id=rid,
            pipeline_name="p",
            relative_path="parallel/../../etc/passwd",
        )
