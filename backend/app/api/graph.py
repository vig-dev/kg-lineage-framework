"""Graph construction, lineage, impact, RCA, and interface graph export."""
import time
from typing import Literal

import networkx as nx
from fastapi import APIRouter, Body, HTTPException, Path, Query

from app.db.connection import get_connection
from app.graph.builder import build_graph as build_networkx_graph
from app.graph.engines import (
    batch_impact, dependency_hotspots, hotspot_neighborhood, impact,
    interface_mismatches, lineage_paths, root_cause,
)
from app.models.schemas import (
    GraphBuildResult, HotspotResult, ImpactBatchRequest, ImpactBatchResult, ImpactResult,
    LineageResult, RCAInterfaceRequest, RCAInterfaceResult, RCARequest, RCAResult,
)

router = APIRouter(tags=["graph"])
_interface_graphs: dict[str, nx.DiGraph] = {}
_full_graph: nx.DiGraph | None = None
_graph_built = False


def _require_graph_build() -> None:
    if not _graph_built:
        raise HTTPException(status_code=409, detail="Build the graph first with POST /graph/build")


def _require_field(graph: nx.DiGraph, field_id: str) -> None:
    if field_id not in graph or graph.nodes[field_id].get("type") != "Field":
        raise HTTPException(status_code=404, detail="field_id not found in current graph")


def _require_interface_graph(interface_id: str) -> nx.DiGraph:
    _require_graph_build()
    graph = _interface_graphs.get(interface_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="interface_id not found in current graph")
    return graph


def _export_interface_graph(graph: nx.DiGraph, direction: str) -> dict:
    """Return only the nodes and edges needed for one interface detail view."""
    mapping_edges = [
        (source, target, attrs) for source, target, attrs in graph.edges(data=True)
        if attrs.get("rel") == "FIELD_MAPS_TO_FIELD"
        and (direction == "all" or attrs.get("direction") == direction)
    ]
    field_ids = {node_id for edge in mapping_edges for node_id in edge[:2]}
    transformation_ids = {attrs["via_transformation_id"] for _, _, attrs in mapping_edges}
    rule_ids = {
        target for transformation_id in transformation_ids for target in graph.successors(transformation_id)
        if graph.edges[transformation_id, target].get("rel") == "TRANSFORMATION_USES_RULE"
    }
    visible_nodes = set(field_ids)
    visible_nodes.update(node_id for node_id, attrs in graph.nodes(data=True) if attrs.get("type") == "Interface")
    visible_nodes.update(transformation_ids)
    visible_nodes.update(rule_ids)
    visible_nodes.update(node_id for node_id, attrs in graph.nodes(data=True) if attrs.get("type") == "RoutingRule")
    visible_nodes.update(graph.nodes[field_id]["system_id"] for field_id in field_ids)

    edges = []
    for source, target, attrs in graph.edges(data=True):
        relation = attrs.get("rel")
        if relation == "FIELD_MAPS_TO_FIELD":
            if direction != "all" and attrs.get("direction") != direction:
                continue
        if source in visible_nodes and target in visible_nodes:
            edges.append({"source": source, "target": target, **attrs})
    return {
        "nodes": [{"id": node_id, **graph.nodes[node_id]} for node_id in sorted(visible_nodes)],
        "edges": edges,
    }


@router.post("/graph/build", response_model=GraphBuildResult, summary="Build the graph after metadata import")
def build_graph():
    global _full_graph, _graph_built, _interface_graphs
    started = time.perf_counter()
    with get_connection() as conn:
        global_started = time.perf_counter()
        full_graph = build_networkx_graph(conn)
        global_graph_build_ms = (time.perf_counter() - global_started) * 1000
        interface_ids = [row["id"] for row in conn.execute("SELECT id FROM interfaces")]
        interface_started = time.perf_counter()
        _interface_graphs = {
            interface_id: build_networkx_graph(conn, interface_id)
            for interface_id in interface_ids
        }
        interface_graph_build_ms = (time.perf_counter() - interface_started) * 1000
        runtime_value_count = conn.execute("SELECT COUNT(*) FROM runtime_values").fetchone()[0]
    _full_graph = full_graph
    _graph_built = True
    return GraphBuildResult(
        node_count=full_graph.number_of_nodes(), edge_count=full_graph.number_of_edges(),
        build_time_ms=round((time.perf_counter() - started) * 1000, 3),
        global_graph_build_ms=round(global_graph_build_ms, 3),
        interface_graph_build_ms=round(interface_graph_build_ms, 3),
        interface_graph_count=len(interface_ids),
        runtime_value_count=runtime_value_count,
    )


@router.get("/graph/hotspots", response_model=HotspotResult, summary="Rank fields by documented dependency reach")
def get_dependency_hotspots(
    interface_id: str | None = Query(None, examples={"int_02": {"summary": "Order interface", "value": "INT_02"}}),
    direction: Literal["request", "response", "all"] = Query("all"),
    limit: int = Query(10, ge=1, le=50),
    focus_field: str | None = Query(None),
):
    """Return a ranked list and one-hop KG section for a selected dependency hotspot."""
    _require_graph_build()
    graph = _require_interface_graph(interface_id) if interface_id else _full_graph
    if graph is None:  # Defensive guard for static type checking and an incomplete graph build.
        raise HTTPException(status_code=409, detail="Build the graph first with POST /graph/build")
    hotspots = dependency_hotspots(graph, direction, limit)
    available_fields = {item["field_id"] for item in hotspots}
    if focus_field and focus_field not in available_fields:
        raise HTTPException(status_code=404, detail="focus_field is not a mapped hotspot in the selected scope and direction")
    selected_field = focus_field or (hotspots[0]["field_id"] if hotspots else "")
    return HotspotResult(
        interface_id=interface_id,
        direction=direction,
        hotspots=hotspots,
        neighborhood=hotspot_neighborhood(graph, selected_field, direction),
    )


@router.get("/lineage/{field_id}", response_model=LineageResult, summary="Trace all upstream lineage branches in one interface")
def get_lineage(
    field_id: str = Path(..., examples={"billing_segment": {"summary": "INT_01 billing segment", "value": "BILLING.billingSegment"}}),
    interface_id: str = Query(..., examples={"int_01": {"summary": "Customer profile interface", "value": "INT_01"}}),
    direction: Literal["request", "response", "all"] = Query("request"),
):
    graph = _require_interface_graph(interface_id)
    _require_field(graph, field_id)
    try:
        paths = lineage_paths(graph, field_id, direction)
        return LineageResult(
            field_id=field_id,
            path=paths[0] if paths else [],
            paths=paths,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/impact/{field_id}", response_model=ImpactResult, summary="Find downstream impact in one interface")
def get_impact(
    field_id: str = Path(..., examples={"order_fan_out": {"summary": "INT_02 order fan-out", "value": "ESB.orderReference"}}),
    interface_id: str = Query(..., examples={"int_02": {"summary": "Customer order interface", "value": "INT_02"}}),
    direction: Literal["request", "response", "all"] = Query("request"),
):
    graph = _require_interface_graph(interface_id)
    _require_field(graph, field_id)
    return ImpactResult(field_id=field_id, impacted=impact(graph, field_id, direction))


@router.post("/impact/batch", response_model=ImpactBatchResult, summary="Find combined impact for several fields")
def get_batch_impact(request: ImpactBatchRequest = Body(openapi_examples={"int_02_change": {"summary": "Order-field change set", "value": {"interface_id": "INT_02", "field_ids": ["CCARE.orderReference", "CCARE.productOfferCode", "CCARE.serviceType"]}}})):
    if not request.field_ids:
        raise HTTPException(status_code=422, detail="field_ids must contain at least one field")
    graph = _require_interface_graph(request.interface_id)
    for field_id in request.field_ids:
        _require_field(graph, field_id)
    return ImpactBatchResult(interface_id=request.interface_id, **batch_impact(graph, request.field_ids, request.direction))


@router.post("/rca", response_model=RCAResult, summary="Find the first expected-versus-actual mismatch")
def get_root_cause(request: RCARequest = Body(openapi_examples={"telecom_failure": {"summary": "INT_01 payload-trace mismatch", "value": {"field_id": "BILLING.billingSegment", "run_id": "MSG-2026-000123", "interface_id": "INT_01", "direction": "request"}}})):
    graph = _require_interface_graph(request.interface_id)
    _require_field(graph, request.field_id)
    try:
        return RCAResult(**root_cause(graph, request.field_id, request.run_id, request.direction))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/rca/interface", response_model=RCAInterfaceResult, summary="List all mismatches in an imported payload trace")
def get_interface_mismatches(request: RCAInterfaceRequest):
    graph = _require_interface_graph(request.interface_id)
    mismatches = interface_mismatches(graph, request.run_id)
    return RCAInterfaceResult(
        interface_id=request.interface_id, run_id=request.run_id,
        mismatch_count=len(mismatches), mismatches=mismatches,
    )


@router.get("/graph/export", summary="Export one interface graph for visualization")
def export_graph(
    interface_id: str = Query(..., examples={"int_02": {"summary": "Export INT_02", "value": "INT_02"}}),
    direction: Literal["request", "response", "all"] = Query("all"),
):
    return _export_interface_graph(_require_interface_graph(interface_id), direction)
