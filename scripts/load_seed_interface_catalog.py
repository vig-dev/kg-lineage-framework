"""Load selected system and interface catalogue records from the versioned seed.

Mapping workbooks remain separate: this script only makes interfaces selectable
in the UI before their corresponding workbook is imported.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.db.connection import get_connection  # noqa: E402


SEED_PATH = ROOT / "data" / "seed" / "telecom_esb.json"


def interface_number(interface_id: str) -> int:
    return int(interface_id.rsplit("_", 1)[1])


def load_catalog(first: int, last: int) -> tuple[list[str], list[str]]:
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    interfaces = [
        item for item in seed["interfaces"]
        if first <= interface_number(item["id"]) <= last
    ]
    if not interfaces:
        raise ValueError(f"No seed interfaces found in range INT_{first:02d} to INT_{last:02d}")
    system_ids = {
        participant["system_id"]
        for interface in interfaces
        for participant in interface["participants"]
    }
    systems = [item for item in seed["systems"] if item["id"] in system_ids]

    with get_connection() as conn:
        conn.executemany(
            "INSERT INTO systems (id, name, type, description) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET name=excluded.name, type=excluded.type, description=excluded.description",
            [(item["id"], item["name"], item.get("type"), item.get("description")) for item in systems],
        )
        for interface in interfaces:
            conn.execute(
                "INSERT INTO interfaces (id, name, protocol, description) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name, protocol=excluded.protocol, description=excluded.description",
                (interface["id"], interface["name"], interface.get("protocol"), interface.get("description")),
            )
            conn.execute("DELETE FROM interface_participants WHERE interface_id = ?", (interface["id"],))
            conn.executemany(
                "INSERT INTO interface_participants (interface_id, system_id, role) VALUES (?, ?, ?)",
                [
                    (interface["id"], participant["system_id"], participant["role"])
                    for participant in interface["participants"]
                ],
            )
        conn.commit()
    return [item["id"] for item in systems], [item["id"] for item in interfaces]


def main():
    parser = argparse.ArgumentParser(description="Load a range of seed interface catalogue records")
    parser.add_argument("--from-interface", type=int, default=7)
    parser.add_argument("--to-interface", type=int, default=15)
    arguments = parser.parse_args()
    if arguments.from_interface > arguments.to_interface:
        parser.error("--from-interface must not exceed --to-interface")
    systems, interfaces = load_catalog(arguments.from_interface, arguments.to_interface)
    print(f"Loaded {len(systems)} systems: {', '.join(systems)}")
    print(f"Loaded {len(interfaces)} interfaces: {', '.join(interfaces)}")


if __name__ == "__main__":
    main()
