"""
Metadata ingestion endpoints. STUB — full implementation is Phase 2.
Design reference: docs/System_Design_Document.md, Section 5.

Each endpoint accepts a JSON array and upserts into the corresponding SQLite
table (idempotent: re-posting the same id updates rather than duplicating).
"""
import sqlite3

from fastapi import APIRouter, HTTPException

from app.db.connection import get_connection
from app.models.schemas import (
    Field, FieldMapping, IngestResult, Interface, Rule, RuntimeValue, System,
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
def load_systems(items: list[System]):
    return _upsert("systems", items, ("id", "name", "type", "description"))


@router.post("/interfaces", response_model=IngestResult)
def load_interfaces(items: list[Interface]):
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


@router.post("/fields", response_model=IngestResult)
def load_fields(items: list[Field]):
    return _upsert("fields", items, ("id", "name", "data_type", "system_id", "description"))


@router.post("/transformations", response_model=IngestResult)
def load_transformations(items: list[Transformation]):
    return _upsert("transformations", items, ("id", "name", "interface_id", "sequence_order", "logic_summary"))


@router.post("/mappings", response_model=IngestResult)
def load_mappings(items: list[FieldMapping]):
    return _upsert("field_mappings", items, ("id", "source_field_id", "target_field_id", "via_transformation_id", "mapping_type"))


@router.post("/rules", response_model=IngestResult)
def load_rules(items: list[Rule]):
    return _upsert("rules", items, ("id", "name", "condition_expr", "action_expr", "transformation_id"))


@router.post("/runtime-values", response_model=IngestResult)
def load_runtime_values(items: list[RuntimeValue]):
    return _upsert("runtime_values", items, ("id", "field_id", "run_id", "value", "timestamp", "is_expected"))
