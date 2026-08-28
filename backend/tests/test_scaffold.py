"""
Scaffold test — confirms the test runner and DB layer both work before any
real feature code is written. Run with: pytest backend/tests
"""
import sqlite3
import tempfile
from pathlib import Path

from app.db.connection import init_db, get_connection


def test_runner_works():
    """Trivial check that pytest itself is wired up correctly."""
    assert 1 + 1 == 2


def test_schema_applies_cleanly():
    """Confirms schema.sql runs without error and creates all 7 expected tables."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "test.db"
        init_db(db_path)
        with get_connection(db_path) as conn:
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
        expected = {
            "systems", "interfaces", "fields", "transformations",
            "interface_participants", "field_mappings", "rules", "routing_rules", "runtime_values",
        }
        assert expected.issubset(tables)


def test_foreign_keys_enforced():
    """Confirms PRAGMA foreign_keys is actually ON, not just set and ignored."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "test.db"
        init_db(db_path)
        with get_connection(db_path) as conn:
            # Attempt to insert a field referencing a non-existent system
            try:
                conn.execute(
                    "INSERT INTO fields (id, name, system_id) VALUES (?, ?, ?)",
                    ("GHOST.field1", "field1", "DOES_NOT_EXIST"),
                )
                conn.commit()
                assert False, "Expected IntegrityError due to missing FK"
            except sqlite3.IntegrityError:
                pass  # expected
