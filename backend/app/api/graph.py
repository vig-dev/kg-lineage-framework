"""
Graph construction, lineage, impact, RCA, and export endpoints.
STUB — full implementation spans Phases 4, 5, 6, 7, 8.
Design reference: docs/System_Design_Document.md, Section 5.
"""
import time

import networkx as nx
from fastapi import APIRouter, Body, HTTPException

from app.db.connection import get_connection
from app.graph.builder import build_graph as build_networkx_graph
from app.graph.engines import impact, lineage, root_cause
from app.models.schemas import GraphBuildResult, LineageResult, ImpactResult, RCARequest, RCAResult

router = APIRouter(tags=["graph"])
_graph: nx.DiGraph | None = None


def _require_graph() -> nx.DiGraph:
    if _graph is None:
        raise HTTPException(status_code=409, detail="Build the graph first with POST /graph/build")
    return _graph


def _require_field(graph: nx.DiGraph, field_id: str) -> None:
    if field_id not in graph or graph.nodes[field_id].get("type") != "Field":
        raise HTTPException(status_code=404, detail="field_id not found in current graph")


@router.post("/graph/build", response_model=GraphBuildResult, summary="Build the graph after metadata import")
def build_graph():
    global _graph
    started = time.perf_counter()
    with get_connection() as conn:
        _graph = build_networkx_graph(conn)
    return GraphBuildResult(
        node_count=_graph.number_of_nodes(), edge_count=_graph.number_of_edges(),
        build_time_ms=round((time.perf_counter() - started) * 1000, 3),
    )


@router.get("/lineage/{field_id}", response_model=LineageResult)
def get_lineage(field_id: str):
    graph = _require_graph()
    _require_field(graph, field_id)
    try:
        return LineageResult(field_id=field_id, path=lineage(graph, field_id))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/impact/{field_id}", response_model=ImpactResult)
def get_impact(field_id: str):
    graph = _require_graph()
    _require_field(graph, field_id)
    return ImpactResult(field_id=field_id, impacted=impact(graph, field_id))


@router.post("/rca", response_model=RCAResult, summary="Find the first expected-versus-actual mismatch")
def get_root_cause(request: RCARequest = Body(openapi_examples={"telecom_failure": {"summary": "INT_01 category mapping failure", "value": {"field_id": "BILLING.billingSegment", "run_id": "telecom-run-001"}}})):
    graph = _require_graph()
    _require_field(graph, request.field_id)
    try:
        return RCAResult(**root_cause(graph, request.field_id, request.run_id))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/graph/export")
def export_graph():
    graph = _require_graph()
    return {
        "nodes": [{"id": node_id, **attrs} for node_id, attrs in graph.nodes(data=True)],
        "edges": [{"source": source, "target": target, **attrs} for source, target, attrs in graph.edges(data=True)],
    }
