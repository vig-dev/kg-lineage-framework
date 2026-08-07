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


def init_db(db_path: Path = DB_PATH) -> None:
    """Create the database file and apply schema.sql. Safe to call repeatedly
    (schema uses CREATE TABLE IF NOT EXISTS)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        with open(SCHEMA_PATH, "r") as f:
            conn.executescript(f.read())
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
