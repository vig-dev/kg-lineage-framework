"""
Lineage, impact, and root-cause analysis engines.

STUB — full implementation is Phases 5, 6, 7 of the project checklist.
Design reference: docs/System_Design_Document.md, Section 6 (algorithms).

Kept as pure functions (graph, params) -> result so each is independently
unit-testable without running the API.
"""
import networkx as nx


def _matches_direction(attrs: dict, direction: str) -> bool:
    return direction == "all" or attrs.get("direction") == direction


def lineage(graph: nx.DiGraph, field_id: str, direction: str = "all") -> list[str]:
    """Return an origin-first upstream chain, excluding ``field_id`` itself."""
    path: list[str] = []
    current = field_id
    visited: set[str] = set()
    while True:
        if current in visited:
            raise ValueError("Lineage contains a request/response cycle")
        visited.add(current)
        upstream = sorted(
            node for node in graph.predecessors(current)
            if graph.edges[node, current].get("rel") == "FIELD_MAPS_TO_FIELD"
            and _matches_direction(graph.edges[node, current], direction)
        )
        if not upstream:
            return list(reversed(path))
        current = upstream[0]
        path.append(current)


def impact(graph: nx.DiGraph, field_id: str, direction: str = "all") -> list[str]:
    """Return all downstream Field nodes reachable through field mappings."""
    mapping_graph = nx.DiGraph(
        (source, target)
        for source, target, attrs in graph.edges(data=True)
        if attrs.get("rel") == "FIELD_MAPS_TO_FIELD" and _matches_direction(attrs, direction)
    )
    return sorted(nx.descendants(mapping_graph, field_id)) if field_id in mapping_graph else []


def batch_impact(graph: nx.DiGraph, field_ids: list[str], direction: str = "all") -> dict:
    """Find the combined downstream impact of several fields."""
    selected = sorted(set(field_ids))
    impacted_by: dict[str, set[str]] = {}
    edge_set: set[tuple[str, str]] = set()

    for source in selected:
        visited = {source}
        pending = [source]
        while pending:
            current = pending.pop(0)
            for target in graph.successors(current):
                attrs = graph.edges[current, target]
                if attrs.get("rel") != "FIELD_MAPS_TO_FIELD" or not _matches_direction(attrs, direction):
                    continue
                edge_set.add((current, target))
                if target not in selected:
                    impacted_by.setdefault(target, set()).add(source)
                if target not in visited:
                    visited.add(target)
                    pending.append(target)

    impacted_fields = sorted(impacted_by)
    return {
        "selected_fields": selected,
        "summary": {"selected_count": len(selected), "impacted_field_count": len(impacted_fields)},
        "impacted_fields": impacted_fields,
        "impacted_by": {field_id: sorted(sources) for field_id, sources in sorted(impacted_by.items())},
        "highlight": {
            "nodes": sorted(set(selected) | set(impacted_fields)),
            "edges": [{"source": source, "target": target} for source, target in sorted(edge_set)],
        },
    }


def root_cause(graph: nx.DiGraph, field_id: str, run_id: str, direction: str = "all") -> dict:
    """Find the first expected/actual mismatch on the field's lineage path."""
    path = lineage(graph, field_id, direction) + [field_id]
    path_values: list[dict] = []
    for current in path:
        observations = [
            graph.nodes[node] for node in graph.successors(current)
            if graph.edges[current, node].get("rel") == "FIELD_HAS_RUNTIME_VALUE"
            and graph.nodes[node].get("run_id") == run_id
        ]
        expected = next((item.get("value") for item in observations if bool(item.get("is_expected"))), None)
        actual = next((item.get("value") for item in observations if not bool(item.get("is_expected"))), None)
        if len(observations) != 2:
            raise ValueError(f"Expected one expected and one actual runtime value for {current!r} in run {run_id!r}")
        path_values.append({"field_id": current, "expected": expected, "actual": actual})
        if actual != expected:
            if current == path[0]:
                return {"divergence_at": None, "rule": None, "path_values": path_values}
            predecessor = path[path.index(current) - 1]
            transformation_id = graph.edges[predecessor, current]["via_transformation_id"]
            rule = next(
                (dict(graph.nodes[node]) for node in graph.successors(transformation_id)
                 if graph.edges[transformation_id, node].get("rel") == "TRANSFORMATION_USES_RULE"),
                None,
            )
            return {"divergence_at": transformation_id, "rule": rule, "path_values": path_values}
    return {"divergence_at": None, "rule": None, "path_values": path_values}
