from __future__ import annotations

from data_concierge_app.engine.context import RunContext


def test_resolve_template_missing_or_null_ctx_becomes_empty() -> None:
    ctx = RunContext(
        run_id="run-1",
        pipeline_id="p",
        pipeline_name="public_event_ingest",
        params={"geo_cell": "south_florida", "category": None},
    )
    assert ctx.resolve_template("{{ ctx.geo_cell }}") == "south_florida"
    assert ctx.resolve_template("{{ ctx.category }}") == ""
    assert ctx.resolve_template("{{ ctx.rank_gte }}") == ""


def test_resolve_params_omits_optional_null_filters() -> None:
    ctx = RunContext(
        run_id="run-1",
        pipeline_id="p",
        pipeline_name="south_florida_public_event",
        params={
            "geo_cell": "south_florida",
            "center_lat": 26.05,
            "center_lon": -80.25,
            "active_from": "2026-01-01",
            "active_to": "2027-12-31",
            "radius_mi": 65,
            "category": None,
            "rank_gte": None,
        },
    )
    resolved = ctx.resolve_params(
        {
            "category": "{{ ctx.category }}",
            "rank_gte": "{{ ctx.rank_gte }}",
        }
    )
    assert resolved == {"category": "", "rank_gte": ""}
