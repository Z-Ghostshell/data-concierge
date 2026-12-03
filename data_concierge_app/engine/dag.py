"""DAG resolution utilities: topological sort, dependency graph, partial execution planning."""

from __future__ import annotations

from collections import defaultdict

from data_concierge_app.schemas.pipeline import EdgeDefinition, NodeDefinition


class DAGError(Exception):
    pass


def build_adjacency(nodes: list[NodeDefinition], edges: list[EdgeDefinition]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Build forward and reverse adjacency lists from edges.

    Returns (forward_adj, reverse_adj) where forward_adj[src] = [targets]
    and reverse_adj[tgt] = [sources].
    """
    node_ids = {n.id for n in nodes}
    forward: dict[str, list[str]] = defaultdict(list)
    reverse: dict[str, list[str]] = defaultdict(list)

    for edge in edges:
        if edge.source not in node_ids or edge.target not in node_ids:
            continue
        forward[edge.source].append(edge.target)
        reverse[edge.target].append(edge.source)

    return dict(forward), dict(reverse)


def topological_sort(nodes: list[NodeDefinition], edges: list[EdgeDefinition]) -> list[str]:
    """Return node IDs in topological order (Kahn's algorithm)."""
    node_ids = [n.id for n in nodes]
    forward, _ = build_adjacency(nodes, edges)

    in_degree: dict[str, int] = dict.fromkeys(node_ids, 0)
    for _src, targets in forward.items():
        for tgt in targets:
            in_degree[tgt] += 1

    queue = [nid for nid in node_ids if in_degree[nid] == 0]
    result: list[str] = []

    while queue:
        queue.sort()
        node = queue.pop(0)
        result.append(node)
        for neighbor in forward.get(node, []):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    if len(result) != len(node_ids):
        raise DAGError("Cycle detected in pipeline DAG")

    return result


def get_execution_plan(
    nodes: list[NodeDefinition],
    edges: list[EdgeDefinition],
    target_node_id: str | None = None,
) -> list[str]:
    """Get the list of node IDs to execute, in topological order.

    If target_node_id is set, only include the target and its upstream dependencies.
    """
    full_order = topological_sort(nodes, edges)

    if target_node_id is None:
        return full_order

    _, reverse = build_adjacency(nodes, edges)
    needed: set[str] = set()

    def _collect_upstream(nid: str) -> None:
        if nid in needed:
            return
        needed.add(nid)
        for dep in reverse.get(nid, []):
            _collect_upstream(dep)

    _collect_upstream(target_node_id)

    return [nid for nid in full_order if nid in needed]


def get_parallel_groups(
    nodes: list[NodeDefinition],
    edges: list[EdgeDefinition],
    execution_plan: list[str],
) -> list[list[str]]:
    """Group nodes into parallel execution layers.

    Nodes in the same group have no dependencies on each other and can
    run concurrently.
    """
    plan_set = set(execution_plan)
    forward, _ = build_adjacency(nodes, edges)

    in_degree: dict[str, int] = dict.fromkeys(execution_plan, 0)
    for src in execution_plan:
        for tgt in forward.get(src, []):
            if tgt in plan_set:
                in_degree[tgt] += 1

    groups: list[list[str]] = []
    remaining = set(execution_plan)

    while remaining:
        layer = sorted(nid for nid in remaining if in_degree[nid] == 0)
        if not layer:
            raise DAGError("Cycle detected during parallel grouping")
        groups.append(layer)
        for nid in layer:
            remaining.remove(nid)
            for tgt in forward.get(nid, []):
                if tgt in remaining:
                    in_degree[tgt] -= 1

    return groups


def build_edge_map(edges: list[EdgeDefinition]) -> dict[str, list[EdgeDefinition]]:
    """Map target_node_id -> list of incoming edges."""
    result: dict[str, list[EdgeDefinition]] = defaultdict(list)
    for edge in edges:
        result[edge.target].append(edge)
    return dict(result)


def get_downstream_node_ids(
    nodes: list[NodeDefinition],
    edges: list[EdgeDefinition],
    node_id: str,
    execution_plan: list[str] | None = None,
) -> set[str]:
    forward, _ = build_adjacency(nodes, edges)
    downstream: set[str] = set()
    queue = list(forward.get(node_id, []))
    while queue:
        nid = queue.pop(0)
        if nid in downstream:
            continue
        downstream.add(nid)
        queue.extend(forward.get(nid, []))
    if execution_plan is not None:
        downstream &= set(execution_plan)
    return downstream


def get_cancel_node_ids(
    nodes: list[NodeDefinition],
    edges: list[EdgeDefinition],
    node_id: str,
    execution_plan: list[str],
) -> set[str]:
    return {node_id} | get_downstream_node_ids(nodes, edges, node_id, execution_plan)
