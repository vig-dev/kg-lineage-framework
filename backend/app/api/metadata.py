"""
Metadata ingestion endpoints. STUB — full implementation is Phase 2.
Design reference: docs/System_Design_Document.md, Section 5.

Each endpoint accepts a JSON array and upserts into the corresponding SQLite
table (idempotent: re-posting the same id updates rather than duplicating).
"""
from fastapi import APIRouter
from app.models.schemas import System, Interface, Field, Transformation, FieldMapping, Rule, IngestResult

router = APIRouter(prefix="/metadata", tags=["metadata"])


@router.post("/systems", response_model=IngestResult)
def load_systems(items: list[System]):
    raise NotImplementedError("Implemented in Phase 2")


@router.post("/interfaces", response_model=IngestResult)
def load_interfaces(items: list[Interface]):
    raise NotImplementedError("Implemented in Phase 2")


@router.post("/fields", response_model=IngestResult)
def load_fields(items: list[Field]):
    raise NotImplementedError("Implemented in Phase 2")


@router.post("/transformations", response_model=IngestResult)
def load_transformations(items: list[Transformation]):
    raise NotImplementedError("Implemented in Phase 2")


@router.post("/mappings", response_model=IngestResult)
def load_mappings(items: list[FieldMapping]):
    raise NotImplementedError("Implemented in Phase 2")


@router.post("/rules", response_model=IngestResult)
def load_rules(items: list[Rule]):
    raise NotImplementedError("Implemented in Phase 2")
