"""Run/node cancellation helpers safe across threads."""

from __future__ import annotations

from data_concierge_app.database.connection import get_db_session
from data_concierge_app.database.models.run import Run
from data_concierge_app.engine.dag import get_cancel_node_ids, get_execution_plan
from data_concierge_app.schemas.pipeline import EdgeDefinition, NodeDefinition


class RunCancelled(Exception):
    pass


def _load_definition(raw: dict) -> tuple[list[NodeDefinition], list[EdgeDefinition]]:
    nodes = [
        NodeDefinition(
            id=n["id"],
            type=n["type"],
            params=n.get("params", {}),
            materialize=n.get("materialize", False),
            max_retries=n.get("max_retries", 0),
            retry_delay_seconds=n.get("retry_delay_seconds", 5.0),
            node_env=n.get("node_env"),
        )
        for n in raw.get("nodes", [])
    ]
    edges = [
        EdgeDefinition(
            **{
                "from": e["from"],
                "to": e["to"],
                "output_key": e.get("output_key"),
                "input_key": e.get("input_key"),
            }
        )
        for e in raw.get("edges", [])
    ]
    return nodes, edges


def is_node_cancel_requested(run_id: str, node_id: str) -> bool:
    with get_db_session() as db:
        run = db.query(Run).filter(Run.id == run_id).first()
        if run is None or not run.cancel_from_node_id:
            return False
        nodes, edges = _load_definition(run.pipeline.definition)
        execution_plan = get_execution_plan(nodes, edges, run.target_node_id)
        cancel_set = get_cancel_node_ids(nodes, edges, run.cancel_from_node_id, execution_plan)
        return node_id in cancel_set
