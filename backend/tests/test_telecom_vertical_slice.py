"""Core graph behaviour against the versioned telecom + ESB demo scenario."""
import json
from pathlib import Path

from app.db.connection import get_connection, init_db
from app.graph.builder import build_graph
from app.graph.engines import batch_impact, impact, lineage, root_cause


SEED_PATH = Path(__file__).parents[2] / "data" / "seed" / "telecom_esb.json"


def _load_seed(db_path: Path) -> None:
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    table_columns = {
        "systems": ("id", "name", "type", "description"),
        "interfaces": ("id", "name", "protocol", "description"),
        "fields": ("id", "name", "data_type", "system_id", "description"),
        "transformations": ("id", "name", "interface_id", "sequence_order", "logic_summary"),
        "mappings": ("id", "source_field_id", "target_field_id", "via_transformation_id", "mapping_type"),
        "rules": ("id", "name", "condition_expr", "action_expr", "transformation_id"),
        "runtime_values": ("id", "field_id", "run_id", "value", "timestamp", "is_expected"),
    }
    table_names = {"mappings": "field_mappings"}
    with get_connection(db_path) as conn:
        for key, columns in table_columns.items():
            sql = f"INSERT INTO {table_names.get(key, key)} ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})"
            conn.executemany(sql, [tuple(item.get(column) for column in columns) for item in seed[key]])
        for interface in seed["interfaces"]:
            conn.executemany(
                "INSERT INTO interface_participants (interface_id, system_id, role) VALUES (?, ?, ?)",
                [(interface["id"], item["system_id"], item["role"]) for item in interface["participants"]],
            )
        conn.commit()


def test_telecom_lineage_impact_and_rca(tmp_path):
    db_path = tmp_path / "telecom.db"
    init_db(db_path)
    _load_seed(db_path)
    with get_connection(db_path) as conn:
        graph = build_graph(conn, "INT_01")
        order_graph = build_graph(conn, "INT_02")

    assert lineage(graph, "BILLING.billingSegment") == [
        "CCARE.customerCategory", "ESB.customerCategory",
    ]
    assert impact(graph, "CCARE.customerCategory") == [
        "BILLING.billingSegment", "ESB.customerCategory",
    ]

    batch = batch_impact(order_graph, ["CCARE.orderReference", "CMOB.orderReference"])
    assert batch["impacted_fields"] == ["BILLING.orderReference", "ESB.orderReference", "ORDERMGMT.orderReference"]
    assert batch["impacted_by"]["ESB.orderReference"] == ["CCARE.orderReference", "CMOB.orderReference"]

    result = root_cause(graph, "BILLING.billingSegment", "telecom-run-001")
    assert result["divergence_at"] == "NormalizeCustomerCategory"
    assert result["rule"]["id"] == "rule-normalize-category"
    assert result["path_values"][1] == {
        "field_id": "ESB.customerCategory", "expected": "PREMIUM", "actual": "STANDARD",
    }
