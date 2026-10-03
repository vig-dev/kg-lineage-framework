"""Metadata import and lookup endpoints for the demonstration workflow."""
import sqlite3
import json
from io import BytesIO

from fastapi import APIRouter, Body, File, HTTPException, Path, UploadFile

from app.db.connection import get_connection
from app.legacy.mapping_workbook import parse_mapping_workbook
from app.legacy.payload_trace import parse_payload_trace
from app.models.schemas import (
    Field, FieldMapping, IngestResult, Interface, PayloadTrace, PayloadTraceImportResult,
    RoutingRule, Rule, System,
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
    {"id": "FSM", "name": "Field Service Management", "type": "target", "description": "Field-service platform"},
]}})):
    return _upsert("systems", items, ("id", "name", "type", "description"))


@router.get("/systems", response_model=list[System])
def get_systems():
    """Return the systems currently stored in the metadata repository."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM systems ORDER BY id").fetchall()
    return [System(**dict(row)) for row in rows]


@router.post("/interfaces", response_model=IngestResult)
def load_interfaces(items: list[Interface] = Body(openapi_examples={"telecom_demo": {"summary": "Four ESB interfaces", "value": [
    {"id": "INT_01", "name": "Customer Profile Synchronisation", "protocol": "SOAP over JMS", "description": "Customer profile update to Billing", "participants": [{"system_id": "CCARE", "role": "source"}, {"system_id": "ESB", "role": "middleware"}, {"system_id": "BILLING", "role": "target"}]},
    {"id": "INT_02", "name": "Customer Order Submission", "protocol": "REST to ESB / JMS fan-out", "description": "Order submission to Order Management and Billing", "participants": [{"system_id": "CCARE", "role": "source"}, {"system_id": "CMOB", "role": "source"}, {"system_id": "ESB", "role": "middleware"}, {"system_id": "ORDERMGMT", "role": "target"}, {"system_id": "BILLING", "role": "target"}]},
    {"id": "INT_03", "name": "Service Request Dispatch", "protocol": "REST via ESB", "description": "Service requests sent to Field Service Management", "participants": [{"system_id": "CCARE", "role": "source"}, {"system_id": "ESB", "role": "middleware"}, {"system_id": "FSM", "role": "target"}]},
    {"id": "INT_04", "name": "Service Appointment Update", "protocol": "REST via ESB", "description": "Appointment updates sent to Field Service Management", "participants": [{"system_id": "CCARE", "role": "source"}, {"system_id": "ESB", "role": "middleware"}, {"system_id": "FSM", "role": "target"}]},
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


def _store_fields(items: list[Field]) -> IngestResult:
    return _upsert("fields", items, ("id", "name", "data_type", "system_id", "description"))


def _store_transformations(items: list[Transformation]) -> IngestResult:
    return _upsert("transformations", items, ("id", "name", "interface_id", "sequence_order", "logic_summary"))


def _store_mappings(items: list[FieldMapping]) -> IngestResult:
    return _upsert("field_mappings", items, ("id", "source_field_id", "target_field_id", "via_transformation_id", "mapping_type", "source_mandatory", "target_mandatory", "message_leg", "direction"))


def _store_rules(items: list[Rule]) -> IngestResult:
    return _upsert("rules", items, ("id", "name", "condition_expr", "action_expr", "transformation_id"))


def load_routing_rules(items: list[RoutingRule]):
    return _upsert("routing_rules", items, ("id", "interface_id", "condition_expr", "action_expr", "description"))


@router.post("/import-payload-trace", response_model=PayloadTraceImportResult, summary="Import one correlated source/ESB/target payload trace")
async def import_payload_trace(
    trace_file: UploadFile = File(description="JSON file containing one interface payload trace and correlation_id"),
):
    """Import payload snapshots and derive safe design expectations for supported rules."""
    if not trace_file.filename or not trace_file.filename.lower().endswith(".json"):
        raise HTTPException(status_code=422, detail="Upload a .json payload trace")
    try:
        trace = PayloadTrace.model_validate(json.loads(await trace_file.read()))
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid payload trace: {exc}") from exc
    try:
        with get_connection() as conn:
            exists = conn.execute("SELECT 1 FROM interfaces WHERE id = ?", (trace.interface_id,)).fetchone()
            if exists is None:
                raise HTTPException(status_code=404, detail="interface_id not found")
            parsed = parse_payload_trace(trace, conn)
            conn.execute("DELETE FROM runtime_values WHERE run_id = ?", (parsed.run_id,))
            conn.executemany(
                "INSERT INTO runtime_values (id, field_id, run_id, value, timestamp, is_expected, stage) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(item.id, item.field_id, item.run_id, item.value, item.timestamp, item.is_expected, item.stage)
                 for item in parsed.runtime_values],
            )
            conn.commit()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Payload trace integrity error: {exc}") from exc
    return PayloadTraceImportResult(
        inserted=len(parsed.runtime_values), updated=0, run_id=parsed.run_id,
        observed_field_count=parsed.observed_field_count,
        expected_field_count=parsed.expected_field_count, warnings=parsed.warnings,
    )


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
    _store_fields(parsed.fields)
    _store_transformations(parsed.transformations)
    _store_rules(parsed.rules)
    load_routing_rules(parsed.routing_rules)
    return _store_mappings(parsed.mappings)
