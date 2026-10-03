"""
SQLite connection management for the metadata repository.

Design reference: docs/System_Design_Document.md, Section 3 & Section 10 (decision #2:
in-memory graph, rebuilt on demand — the SQLite layer below it is the persistent
source of truth for metadata).
"""
import sqlite3
from pathlib import Path
from contextlib import contextmanager

DB_PATH = Path(__file__).parent.parent.parent / "data" / "metadata.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    """Add a new optional schema column when opening an older local database."""
    columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db(db_path: Path = DB_PATH) -> None:
    """Create the database file and apply schema.sql. Safe to call repeatedly
    (schema uses CREATE TABLE IF NOT EXISTS)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        with open(SCHEMA_PATH, "r") as f:
            conn.executescript(f.read())
        _add_column_if_missing(conn, "field_mappings", "source_mandatory", "BOOLEAN NOT NULL DEFAULT 1")
        _add_column_if_missing(conn, "field_mappings", "target_mandatory", "BOOLEAN NOT NULL DEFAULT 1")
        _add_column_if_missing(conn, "field_mappings", "message_leg", "TEXT")
        _add_column_if_missing(conn, "field_mappings", "direction", "TEXT NOT NULL DEFAULT 'request'")
        _add_column_if_missing(conn, "runtime_values", "stage", "TEXT")
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_connection(db_path: Path = DB_PATH):
    """Context-managed connection with foreign keys enforced and Row factory
    for dict-like access."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


if __name__ == "__main__":
    # Manual sanity check: python -m app.db.connection
    init_db()
    with get_connection() as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        print("Tables created:", [t["name"] for t in tables])
