"""
Graph construction, lineage, impact, RCA, and export endpoints.
STUB — full implementation spans Phases 4, 5, 6, 7, 8.
Design reference: docs/System_Design_Document.md, Section 5.
"""
from fastapi import APIRouter, HTTPException
from app.models.schemas import GraphBuildResult, LineageResult, ImpactResult, RCARequest, RCAResult

router = APIRouter(tags=["graph"])


@router.post("/graph/build", response_model=GraphBuildResult)
def build_graph():
    raise NotImplementedError("Implemented in Phase 4")


@router.get("/lineage/{field_id}", response_model=LineageResult)
def get_lineage(field_id: str):
    raise NotImplementedError("Implemented in Phase 5")


@router.get("/impact/{field_id}", response_model=ImpactResult)
def get_impact(field_id: str):
    raise NotImplementedError("Implemented in Phase 6")


@router.post("/rca", response_model=RCAResult)
def get_root_cause(request: RCARequest):
    raise NotImplementedError("Implemented in Phase 7")


@router.get("/graph/export")
def export_graph():
    raise NotImplementedError("Implemented in Phase 8")
