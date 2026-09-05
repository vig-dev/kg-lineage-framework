"""
Graph construction, lineage, impact, RCA, and export endpoints.
STUB — full implementation spans Phases 4, 5, 6, 7, 8.
Design reference: docs/System_Design_Document.md, Section 5.
"""
import time

import networkx as nx
from fastapi import APIRouter, Body, HTTPException, Path, Query

from app.db.connection import get_connection
from app.graph.builder import build_graph as build_networkx_graph
from app.graph.engines import batch_impact, impact, lineage, root_cause
from app.models.schemas import (
    GraphBuildResult, ImpactBatchRequest, ImpactBatchResult, ImpactResult,
    LineageResult, RCARequest, RCAResult,
)

router = APIRouter(tags=["graph"])
_graph: nx.DiGraph | None = None
_interface_graphs: dict[str, nx.DiGraph] = {}


def _require_graph() -> nx.DiGraph:
    if _graph is None:
        raise HTTPException(status_code=409, detail="Build the graph first with POST /graph/build")
    return _graph


def _require_field(graph: nx.DiGraph, field_id: str) -> None:
    if field_id not in graph or graph.nodes[field_id].get("type") != "Field":
        raise HTTPException(status_code=404, detail="field_id not found in current graph")


def _require_interface_graph(interface_id: str) -> nx.DiGraph:
    _require_graph()
    graph = _interface_graphs.get(interface_id)
    if graph is None:
        raise HTTPException(status_code=404, detail="interface_id not found in current graph")
    return graph


@router.post("/graph/build", response_model=GraphBuildResult, summary="Build the graph after metadata import")
def build_graph():
    global _graph, _interface_graphs
    started = time.perf_counter()
    with get_connection() as conn:
        _graph = build_networkx_graph(conn)
        interface_ids = [row["id"] for row in conn.execute("SELECT id FROM interfaces")]
        _interface_graphs = {
            interface_id: build_networkx_graph(conn, interface_id)
            for interface_id in interface_ids
        }
    return GraphBuildResult(
        node_count=_graph.number_of_nodes(), edge_count=_graph.number_of_edges(),
        build_time_ms=round((time.perf_counter() - started) * 1000, 3),
    )


@router.get("/lineage/{field_id}", response_model=LineageResult, summary="Trace upstream lineage in one interface")
def get_lineage(
    field_id: str = Path(..., examples={"billing_segment": {"summary": "INT_01 billing segment", "value": "BILLING.billingSegment"}}),
    interface_id: str = Query(..., examples={"int_01": {"summary": "Customer profile interface", "value": "INT_01"}}),
):
    graph = _require_interface_graph(interface_id)
    _require_field(graph, field_id)
    try:
        return LineageResult(field_id=field_id, path=lineage(graph, field_id))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/impact/{field_id}", response_model=ImpactResult, summary="Find downstream impact in one interface")
def get_impact(
    field_id: str = Path(..., examples={"order_fan_out": {"summary": "INT_02 order fan-out", "value": "ESB.orderReference"}}),
    interface_id: str = Query(..., examples={"int_02": {"summary": "Customer order interface", "value": "INT_02"}}),
):
    graph = _require_interface_graph(interface_id)
    _require_field(graph, field_id)
    return ImpactResult(field_id=field_id, impacted=impact(graph, field_id))


@router.post("/impact/batch", response_model=ImpactBatchResult, summary="Find combined impact for several fields")
def get_batch_impact(request: ImpactBatchRequest = Body(openapi_examples={"int_02_change": {"summary": "Order-field change set", "value": {"interface_id": "INT_02", "field_ids": ["CCARE.orderReference", "CCARE.productOfferCode", "CCARE.serviceType"]}}})):
    if not request.field_ids:
        raise HTTPException(status_code=422, detail="field_ids must contain at least one field")
    graph = _require_interface_graph(request.interface_id)
    for field_id in request.field_ids:
        _require_field(graph, field_id)
    return ImpactBatchResult(interface_id=request.interface_id, **batch_impact(graph, request.field_ids))


@router.post("/rca", response_model=RCAResult, summary="Find the first expected-versus-actual mismatch")
def get_root_cause(request: RCARequest = Body(openapi_examples={"telecom_failure": {"summary": "INT_01 category mapping failure", "value": {"field_id": "BILLING.billingSegment", "run_id": "telecom-run-001"}}})):
    graph = _require_graph()
    _require_field(graph, request.field_id)
    try:
        return RCAResult(**root_cause(graph, request.field_id, request.run_id))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/graph/export", summary="Export graph nodes and edges for visualization")
def export_graph():
    graph = _require_graph()
    return {
        "nodes": [{"id": node_id, **attrs} for node_id, attrs in graph.nodes(data=True)],
        "edges": [{"source": source, "target": target, **attrs} for source, target, attrs in graph.edges(data=True)],
    }
