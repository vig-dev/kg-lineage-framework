"""
Metadata ingestion endpoints. STUB — full implementation is Phase 2.
Design reference: docs/System_Design_Document.md, Section 5.

Each endpoint accepts a JSON array and upserts into the corresponding SQLite
table (idempotent: re-posting the same id updates rather than duplicating).
"""
import sqlite3
from io import BytesIO

from fastapi import APIRouter, Body, File, HTTPException, Path, UploadFile

from app.db.connection import get_connection
from app.legacy.mapping_workbook import parse_mapping_workbook
from app.models.schemas import (
    Field, FieldMapping, IngestResult, Interface, RoutingRule, Rule, RuntimeValue, System,
    Transformation,
)

router = APIRouter(prefix="/metadata", tags=["metadata"])


def _upsert(table: str, items: list, columns: tuple[str, ...]) -> IngestResult:
    """Idempotently persist Pydantic entities and report insert/update counts."""
    inserted = updated = 0
    assignments = ", ".join(f"{column}=excluded.{column}" for column in columns if column != "id")
    placeholders = ", ".join("?" for _ in columns)
    sql = (
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders}) "
        f"ON CONFLICT(id) DO UPDATE SET {assignments}"
    )
    try:
        with get_connection() as conn:
            for item in items:
                record = item.model_dump()
                exists = conn.execute(f"SELECT 1 FROM {table} WHERE id = ?", (record["id"],)).fetchone()
                conn.execute(sql, tuple(record[column] for column in columns))
                if exists:
                    updated += 1
                else:
                    inserted += 1
            conn.commit()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Metadata integrity error: {exc}") from exc
    return IngestResult(inserted=inserted, updated=updated)


@router.post("/systems", response_model=IngestResult)
def load_systems(items: list[System] = Body(openapi_examples={"telecom_demo": {"summary": "Telecom applications", "value": [
    {"id": "CCARE", "name": "Customer Care", "type": "source", "description": "Legacy customer-care application"},
    {"id": "CMOB", "name": "Customer Mobile App", "type": "source", "description": "Self-service mobile channel"},
    {"id": "ESB", "name": "Integration ESB", "type": "hub", "description": "Enterprise service bus"},
    {"id": "BILLING", "name": "Billing Platform", "type": "target", "description": "Postpaid billing application"},
    {"id": "ORDERMGMT", "name": "Order Management", "type": "target", "description": "Order fulfilment application"},
]}})):
    return _upsert("systems", items, ("id", "name", "type", "description"))


@router.get("/systems", response_model=list[System])
def get_systems():
    """Return the systems currently stored in the metadata repository."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM systems ORDER BY id").fetchall()
    return [System(**dict(row)) for row in rows]


@router.post("/interfaces", response_model=IngestResult)
def load_interfaces(items: list[Interface] = Body(openapi_examples={"telecom_demo": {"summary": "Two ESB interfaces", "value": [
    {"id": "INT_01", "name": "Customer Profile Synchronisation", "protocol": "SOAP over JMS", "description": "Customer profile update to Billing", "participants": [{"system_id": "CCARE", "role": "source"}, {"system_id": "ESB", "role": "middleware"}, {"system_id": "BILLING", "role": "target"}]},
    {"id": "INT_02", "name": "Customer Order Submission", "protocol": "REST to ESB / JMS fan-out", "description": "Order submission to Order Management and Billing", "participants": [{"system_id": "CCARE", "role": "source"}, {"system_id": "CMOB", "role": "source"}, {"system_id": "ESB", "role": "middleware"}, {"system_id": "ORDERMGMT", "role": "target"}, {"system_id": "BILLING", "role": "target"}]},
]}})):
    inserted = updated = 0
    try:
        with get_connection() as conn:
            for item in items:
                record = item.model_dump()
                exists = conn.execute("SELECT 1 FROM interfaces WHERE id = ?", (record["id"],)).fetchone()
                conn.execute(
                    "INSERT INTO interfaces (id, name, protocol, description) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(id) DO UPDATE SET name=excluded.name, protocol=excluded.protocol, description=excluded.description",
                    (record["id"], record["name"], record["protocol"], record["description"]),
                )
                conn.execute("DELETE FROM interface_participants WHERE interface_id = ?", (record["id"],))
                conn.executemany(
                    "INSERT INTO interface_participants (interface_id, system_id, role) VALUES (?, ?, ?)",
                    [(record["id"], participant["system_id"], participant["role"]) for participant in record["participants"]],
                )
                if exists:
                    updated += 1
                else:
                    inserted += 1
            conn.commit()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Metadata integrity error: {exc}") from exc
    return IngestResult(inserted=inserted, updated=updated)


def _read_interface(interface_id: str) -> Interface:
    """Read one interface with its participating systems."""
    with get_connection() as conn:
        interface = conn.execute("SELECT * FROM interfaces WHERE id = ?", (interface_id,)).fetchone()
        if interface is None:
            raise HTTPException(status_code=404, detail="interface_id not found")
        participants = conn.execute(
            "SELECT system_id, role FROM interface_participants WHERE interface_id = ? "
            "ORDER BY CASE role WHEN 'source' THEN 1 WHEN 'middleware' THEN 2 ELSE 3 END, system_id",
            (interface_id,),
        ).fetchall()
    return Interface(**dict(interface), participants=[dict(row) for row in participants])


@router.get("/interfaces", response_model=list[Interface])
def get_interfaces():
    """Return all interfaces with their source, middleware, and target systems."""
    with get_connection() as conn:
        interface_ids = [row["id"] for row in conn.execute("SELECT id FROM interfaces ORDER BY id").fetchall()]
    return [_read_interface(interface_id) for interface_id in interface_ids]


@router.get("/interfaces/{interface_id}", response_model=Interface, summary="Get one interface with participants")
def get_interface(interface_id: str = Path(..., examples={"int_02": {"summary": "Multi-party order interface", "value": "INT_02"}})):
    """Return one interface and its participant details."""
    return _read_interface(interface_id)


@router.post("/fields", response_model=IngestResult)
def load_fields(items: list[Field] = Body(openapi_examples={"single_field": {"summary": "A field from INT_01", "value": [{"id": "CCARE.customerCategory", "name": "customerCategory", "data_type": "string", "system_id": "CCARE", "description": "Customer segment from Customer Care"}]}})):
    return _upsert("fields", items, ("id", "name", "data_type", "system_id", "description"))


@router.post("/transformations", response_model=IngestResult)
def load_transformations(items: list[Transformation] = Body(openapi_examples={"category_normalization": {"summary": "Customer category rule", "value": [{"id": "NormalizeCustomerCategory", "name": "Normalize Customer Category", "interface_id": "INT_01", "sequence_order": 1, "logic_summary": "Map VIP to PREMIUM before publishing"}]}})):
    return _upsert("transformations", items, ("id", "name", "interface_id", "sequence_order", "logic_summary"))


@router.post("/mappings", response_model=IngestResult)
def load_mappings(items: list[FieldMapping] = Body(openapi_examples={"category_mapping": {"summary": "Conditional mapping with mandatory flags", "value": [{"id": "map-001", "source_field_id": "CCARE.customerCategory", "target_field_id": "ESB.customerCategory", "via_transformation_id": "NormalizeCustomerCategory", "mapping_type": "conditional", "source_mandatory": True, "target_mandatory": True}]}})):
    return _upsert("field_mappings", items, ("id", "source_field_id", "target_field_id", "via_transformation_id", "mapping_type", "source_mandatory", "target_mandatory", "message_leg", "direction"))


@router.post("/rules", response_model=IngestResult)
def load_rules(items: list[Rule] = Body(openapi_examples={"vip_rule": {"summary": "VIP normalization rule", "value": [{"id": "rule-normalize-category", "name": "VIP category normalization", "condition_expr": "customerCategory == 'VIP'", "action_expr": "customerCategory = 'PREMIUM'", "transformation_id": "NormalizeCustomerCategory"}]}})):
    return _upsert("rules", items, ("id", "name", "condition_expr", "action_expr", "transformation_id"))


def load_routing_rules(items: list[RoutingRule]):
    return _upsert("routing_rules", items, ("id", "interface_id", "condition_expr", "action_expr", "description"))


@router.post("/runtime-values", response_model=IngestResult)
def load_runtime_values(items: list[RuntimeValue] = Body(openapi_examples={"rca_demo": {"summary": "Expected and actual values for RCA", "value": [
    {"id": "rv-001", "field_id": "CCARE.customerCategory", "run_id": "telecom-run-001", "value": "VIP", "is_expected": True},
    {"id": "rv-002", "field_id": "CCARE.customerCategory", "run_id": "telecom-run-001", "value": "VIP", "is_expected": False},
    {"id": "rv-003", "field_id": "ESB.customerCategory", "run_id": "telecom-run-001", "value": "PREMIUM", "is_expected": True},
    {"id": "rv-004", "field_id": "ESB.customerCategory", "run_id": "telecom-run-001", "value": "STANDARD", "is_expected": False},
    {"id": "rv-005", "field_id": "BILLING.billingSegment", "run_id": "telecom-run-001", "value": "PREMIUM_POSTPAID", "is_expected": True},
    {"id": "rv-006", "field_id": "BILLING.billingSegment", "run_id": "telecom-run-001", "value": "STANDARD_POSTPAID", "is_expected": False},
]}})):
    return _upsert("runtime_values", items, ("id", "field_id", "run_id", "value", "timestamp", "is_expected"))


def _clear_previous_workbook_import(interface_id: str) -> None:
    """Remove only metadata created by an earlier import of this workbook."""
    prefix = f"{interface_id}_%"
    with get_connection() as conn:
        conn.execute("DELETE FROM routing_rules WHERE interface_id = ?", (interface_id,))
        conn.execute("DELETE FROM rules WHERE transformation_id LIKE ?", (prefix,))
        conn.execute("DELETE FROM field_mappings WHERE via_transformation_id LIKE ?", (prefix,))
        conn.execute("DELETE FROM transformations WHERE id LIKE ?", (prefix,))
        conn.commit()


@router.post("/import-legacy-workbook/{interface_id}", response_model=IngestResult, summary="Import a legacy ESB mapping workbook")
async def import_legacy_workbook(
    interface_id: str = Path(..., examples={"int_01": {"summary": "Customer profile interface", "value": "INT_01"}}),
    workbook: UploadFile = File(description="Choose INT_XX_Legacy_ESB_Mapping_Sheets.xlsx from data/legacy_artifacts/mapping_sheets/"),
):
    """Read one legacy mapping workbook after its systems and interface are loaded."""
    if not workbook.filename or not workbook.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=422, detail="Upload an .xlsx mapping workbook")
    try:
        parsed = parse_mapping_workbook(BytesIO(await workbook.read()), interface_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    _clear_previous_workbook_import(interface_id)
    load_fields(parsed.fields)
    load_transformations(parsed.transformations)
    load_rules(parsed.rules)
    load_routing_rules(parsed.routing_rules)
    return load_mappings(parsed.mappings)
