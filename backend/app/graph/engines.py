"""
Lineage, impact, and root-cause analysis engines.

Kept as pure functions (graph, params)
"""
import networkx as nx


def _matches_direction(attrs: dict, direction: str) -> bool:
    return direction == "all" or attrs.get("direction") == direction


def lineage(graph: nx.DiGraph, field_id: str, direction: str = "all") -> list[str]:
    """Return the first stable upstream lineage branch for compatibility.

    Use :func:`lineage_paths` for the complete upstream lineage DAG. The
    single branch remains necessary for field-specific RCA, which evaluates
    one deterministic chain at a time.
    """
    paths = lineage_paths(graph, field_id, direction)
    return paths[0] if paths else []


def lineage_paths(graph: nx.DiGraph, field_id: str, direction: str = "all") -> list[list[str]]:
    """Return every documented origin-to-selected-field lineage branch.

    Each returned branch is origin-first and excludes ``field_id`` itself, so
    callers can append the selected field consistently. A convergent mapping
    therefore returns multiple branches rather than silently selecting one
    predecessor. Cycles are rejected because they do not represent valid
    directional lineage.
    """
    def expand(current: str, visiting: set[str]) -> list[list[str]]:
        upstream = sorted(
            node for node in graph.predecessors(current)
            if graph.edges[node, current].get("rel") == "FIELD_MAPS_TO_FIELD"
            and _matches_direction(graph.edges[node, current], direction)
        )
        if not upstream:
            return [[current]]

        paths: list[list[str]] = []
        for predecessor in upstream:
            if predecessor in visiting:
                raise ValueError("Lineage contains a request/response cycle")
            for prefix in expand(predecessor, visiting | {predecessor}):
                paths.append([*prefix, current])
        return paths

    full_paths = expand(field_id, {field_id})
    branches = {tuple(path[:-1]) for path in full_paths if len(path) > 1}
    return [list(branch) for branch in sorted(branches)]


def impact(graph: nx.DiGraph, field_id: str, direction: str = "all") -> list[str]:
    """Return all downstream Field nodes reachable through field mappings."""
    mapping_graph = nx.DiGraph(
        (source, target)
        for source, target, attrs in graph.edges(data=True)
        if attrs.get("rel") == "FIELD_MAPS_TO_FIELD" and _matches_direction(attrs, direction)
    )
    return sorted(nx.descendants(mapping_graph, field_id)) if field_id in mapping_graph else []


def _field_mapping_graph(graph: nx.DiGraph, direction: str) -> nx.DiGraph:
    """Return only field-to-field mappings in the requested message direction."""
    mapping_graph = nx.DiGraph()
    for source, target, attrs in graph.edges(data=True):
        if attrs.get("rel") != "FIELD_MAPS_TO_FIELD" or not _matches_direction(attrs, direction):
            continue
        mapping_graph.add_edge(source, target, **attrs)
    return mapping_graph


def _interface_ids_for_field(graph: nx.DiGraph, mapping_graph: nx.DiGraph, field_id: str) -> list[str]:
    """Find interfaces that document a mapping to or from one field."""
    interface_ids = set()
    for source, target, attrs in mapping_graph.in_edges(field_id, data=True):
        transformation = graph.nodes.get(attrs.get("via_transformation_id"), {})
        if transformation.get("interface_id"):
            interface_ids.add(transformation["interface_id"])
    for source, target, attrs in mapping_graph.out_edges(field_id, data=True):
        transformation = graph.nodes.get(attrs.get("via_transformation_id"), {})
        if transformation.get("interface_id"):
            interface_ids.add(transformation["interface_id"])
    return sorted(interface_ids)


def dependency_hotspots(graph: nx.DiGraph, direction: str = "all", limit: int = 10) -> list[dict]:
    """Rank mapped fields by their documented dependency reach.

    The counts are intentionally descriptive rather than a production-risk prediction:
    they describe only dependencies represented in the imported mapping artefacts.
    """
    mapping_graph = _field_mapping_graph(graph, direction)
    hotspots = []
    for field_id in mapping_graph.nodes:
        upstream_count = len(nx.ancestors(mapping_graph, field_id))
        downstream_count = len(nx.descendants(mapping_graph, field_id))
        hotspots.append({
            "field_id": field_id,
            "interface_ids": _interface_ids_for_field(graph, mapping_graph, field_id),
            "upstream_count": upstream_count,
            "downstream_count": downstream_count,
            "direct_input_count": mapping_graph.in_degree(field_id),
            "direct_fan_out": mapping_graph.out_degree(field_id),
            "dependency_score": upstream_count + downstream_count,
        })
    return sorted(
        hotspots,
        key=lambda item: (-item["dependency_score"], -item["downstream_count"], -item["direct_fan_out"], item["field_id"]),
    )[:limit]


def hotspot_neighborhood(graph: nx.DiGraph, field_id: str, direction: str = "all") -> dict:
    """Return the one-hop mapped neighbourhood that explains a hotspot's score."""
    mapping_graph = _field_mapping_graph(graph, direction)
    if field_id not in mapping_graph:
        return {"focus_field": field_id, "nodes": [], "edges": []}

    upstream = sorted(mapping_graph.predecessors(field_id))
    downstream = sorted(mapping_graph.successors(field_id))
    node_kind = {field_id: "focus"}
    node_kind.update({node_id: "upstream" for node_id in upstream})
    node_kind.update({node_id: "downstream" for node_id in downstream})
    visible_nodes = set(node_kind)
    edges = [
        {
            "source": source,
            "target": target,
            "mapping_type": attrs.get("mapping_type", "direct"),
        }
        for source, target, attrs in mapping_graph.edges(data=True)
        if source in visible_nodes and target in visible_nodes
        and (source == field_id or target == field_id)
    ]
    return {
        "focus_field": field_id,
        "nodes": [
            {
                "field_id": node_id,
                "kind": node_kind[node_id],
                "interface_ids": _interface_ids_for_field(graph, mapping_graph, node_id),
            }
            for node_id in sorted(visible_nodes)
        ],
        "edges": sorted(edges, key=lambda item: (item["source"], item["target"])),
    }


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
    """Find the first expected/actual mismatch on one stable lineage branch."""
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


def interface_mismatches(graph: nx.DiGraph, run_id: str) -> list[dict]:
    """Compare every observed field in one trace without requiring a selected field."""
    mismatches: list[dict] = []
    for field_id, attrs in graph.nodes(data=True):
        if attrs.get("type") != "Field":
            continue
        observations = [
            graph.nodes[node] for node in graph.successors(field_id)
            if graph.edges[field_id, node].get("rel") == "FIELD_HAS_RUNTIME_VALUE"
            and graph.nodes[node].get("run_id") == run_id
        ]
        expected = next((item.get("value") for item in observations if bool(item.get("is_expected"))), None)
        actual_item = next((item for item in observations if not bool(item.get("is_expected"))), None)
        if actual_item is not None and expected is not None and actual_item.get("value") != expected:
            mismatches.append({
                "field_id": field_id,
                "expected": expected,
                "actual": actual_item.get("value"),
                "stage": actual_item.get("stage"),
            })
    return sorted(mismatches, key=lambda item: item["field_id"])
