from pathlib import Path

import yaml

from data_concierge_app.crawler.models import CrawlManifest
from data_concierge_app.crawler.spec import load_extraction_spec

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
EXAMPLE_PRODUCT_SPEC = FIXTURES / "crawler_specs" / "example_product.yaml"


def test_load_example_product_spec():
    spec = load_extraction_spec(str(EXAMPLE_PRODUCT_SPEC))
    assert spec.entity_type == "product"
    assert any(f.name == "title" for f in spec.fields)
    errors = spec.validate_payload({"title": "X"})
    assert errors == []
    errors = spec.validate_payload({})
    assert any("title" in e for e in errors)


def test_manifest_yaml_roundtrip(tmp_path: Path):
    manifest = CrawlManifest(
        run_id="r1",
        pipeline_name="test",
        started_at="2026-05-31T00:00:00+00:00",
        extraction_goal="goal",
    )
    path = tmp_path / "manifest.yaml"
    path.write_text(yaml.safe_dump(manifest.model_dump(mode="json"), sort_keys=False), encoding="utf-8")
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    again = CrawlManifest.model_validate(loaded)
    assert again.run_id == "r1"
