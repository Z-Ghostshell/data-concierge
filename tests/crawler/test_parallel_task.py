from data_concierge_app.crawler.models import ExtractionSpec, FieldSpec
from data_concierge_app.crawler.parallel_task import (
    build_task_input,
    build_task_spec,
    entities_from_run_result,
)


def test_build_task_spec_text_when_no_fields():
    spec = ExtractionSpec(goal="Summarize the homepage", entity_type="summary")
    ts = build_task_spec(spec)
    assert ts["output_schema"]["type"] == "text"
    assert "Summarize" in ts["output_schema"]["description"]


def test_build_task_spec_json_when_fields():
    spec = ExtractionSpec(
        goal="Extract product",
        entity_type="product",
        fields=[FieldSpec(name="title", type="string", required=True)],
    )
    ts = build_task_spec(spec)
    assert ts["output_schema"]["type"] == "json"
    assert "title" in ts["output_schema"]["json_schema"]["properties"]


def test_build_task_input_includes_url():
    spec = ExtractionSpec(goal="Get pricing", entity_type="page")
    text = build_task_input("https://example.com", spec)
    assert "https://example.com" in text
    assert "Get pricing" in text


def test_entities_from_text_output():
    spec = ExtractionSpec(goal="Overview", entity_type="company")
    run_result = {
        "output": {
            "type": "text",
            "content": "# Hello\n\nSome markdown.",
            "basis": [{"field": "output", "citations": []}],
        },
        "run": {"run_id": "trun_x", "status": "completed"},
    }
    entities = entities_from_run_result("https://example.com", spec, run_result)
    assert len(entities) == 1
    assert entities[0].payload["content"].startswith("# Hello")
    assert "_parallel_basis" in entities[0].payload
