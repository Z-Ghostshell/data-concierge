from __future__ import annotations

import yaml

from data_concierge_app.config_paths import resolve_pipeline_asset_path
from data_concierge_app.pipeline_bounds import expand_pipeline_yaml

_TEMPLATE = resolve_pipeline_asset_path("templates", "weather", "weather_forecast_ingest.yaml")
_SOUTH_FLORIDA_BOUND = {
    "description": "South Florida bounded ingest",
    "context": {
        "geo_cell": "south_florida",
        "center_lat": 26.05,
        "center_lon": -80.25,
        "active_from": "2026-01-01",
        "active_to": "2027-12-31",
        "radius_mi": 65,
    },
}


def test_expand_pipeline_yaml_with_bounds() -> None:
    template = yaml.safe_load(_TEMPLATE.read_text())
    template["bounds"] = {"south_florida_weather": _SOUTH_FLORIDA_BOUND}
    expanded = expand_pipeline_yaml(template)
    names = [d["name"] for d in expanded]
    assert names == ["weather_forecast_ingest", "south_florida_weather"]
