"""Core graph behaviour using the same prepared legacy workbooks as the demo."""
import json
from io import BytesIO
from pathlib import Path

from app.db.connection import get_connection, init_db
from app.graph.builder import build_graph
from app.graph.engines import (
    batch_impact, dependency_hotspots, hotspot_neighborhood, impact,
    interface_mismatches, lineage, lineage_paths, root_cause,
)
from app.legacy.mapping_workbook import parse_mapping_workbook
from app.legacy.payload_trace import parse_payload_trace
from app.models.schemas import PayloadTrace


SEED_PATH = Path(__file__).parents[2] / "data" / "seed" / "telecom_esb.json"
WORKBOOKS = Path(__file__).parents[2] / "data" / "legacy_artifacts" / "mapping_sheets"
EXTENDED_TEST_INTERFACES = [f"INT_{number:02d}" for number in range(10, 20)]


def _insert(conn, table: str, columns: tuple[str, ...], records: list) -> None:
    placeholders = ", ".join("?" for _ in columns)
    conn.executemany(
        f"INSERT OR IGNORE INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
        [tuple(getattr(record, column) for column in columns) for record in records],
    )


def _load_demo_metadata(db_path: Path) -> None:
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    with get_connection(db_path) as conn:
        conn.executemany(
            "INSERT INTO systems (id, name, type, description) VALUES (?, ?, ?, ?)",
            [(item["id"], item["name"], item.get("type"), item.get("description")) for item in seed["systems"]],
        )
        for interface in seed["interfaces"]:
            conn.execute(
                "INSERT INTO interfaces (id, name, protocol, description) VALUES (?, ?, ?, ?)",
                (interface["id"], interface["name"], interface.get("protocol"), interface.get("description")),
            )
            conn.executemany(
                "INSERT INTO interface_participants (interface_id, system_id, role) VALUES (?, ?, ?)",
                [(interface["id"], participant["system_id"], participant["role"])
                 for participant in interface["participants"]],
            )
        conn.commit()


def _load_workbook(db_path: Path, interface_id: str) -> None:
    parsed = parse_mapping_workbook(
        BytesIO((WORKBOOKS / f"{interface_id}_Legacy_ESB_Mapping_Sheets.xlsx").read_bytes()), interface_id,
    )
    with get_connection(db_path) as conn:
        _insert(conn, "fields", ("id", "name", "data_type", "system_id", "description"), parsed.fields)
        _insert(conn, "transformations", ("id", "name", "interface_id", "sequence_order", "logic_summary"), parsed.transformations)
        _insert(conn, "rules", ("id", "name", "condition_expr", "action_expr", "transformation_id"), parsed.rules)
        _insert(conn, "routing_rules", ("id", "interface_id", "condition_expr", "action_expr", "description"), parsed.routing_rules)
        _insert(conn, "field_mappings", (
            "id", "source_field_id", "target_field_id", "via_transformation_id", "mapping_type",
            "source_mandatory", "target_mandatory", "message_leg", "direction",
        ), parsed.mappings)
        conn.commit()


def _load_payload_trace(db_path: Path, run_id: str = "payload-run-001") -> None:
    trace = PayloadTrace.model_validate({
        "interface_id": "INT_01", "correlation_id": run_id, "direction": "request",
        "payloads": [
            {"stage": "source", "system_id": "CCARE", "data": {"customerCategory": "VIP"}},
            {"stage": "esb_output", "system_id": "ESB", "data": {"customerCategory": "STANDARD"}},
            {"stage": "target", "system_id": "BILLING", "data": {"billingSegment": "STANDARD_POSTPAID"}},
        ],
    })
    with get_connection(db_path) as conn:
        parsed = parse_payload_trace(trace, conn)
        conn.executemany(
            "INSERT INTO runtime_values (id, field_id, run_id, value, timestamp, is_expected, stage) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(item.id, item.field_id, item.run_id, item.value, item.timestamp, item.is_expected, item.stage)
             for item in parsed.runtime_values],
        )
        conn.commit()


def test_prepared_workbooks_support_lineage_impact_and_rca(tmp_path):
    db_path = tmp_path / "telecom.db"
    init_db(db_path)
    _load_demo_metadata(db_path)
    _load_workbook(db_path, "INT_01")
    _load_workbook(db_path, "INT_02")
    _load_payload_trace(db_path)
    with get_connection(db_path) as conn:
        graph = build_graph(conn, "INT_01")
        order_graph = build_graph(conn, "INT_02")

    assert lineage(graph, "BILLING.billingSegment", "request") == [
        "CCARE.customerCategory", "ESB.customerCategory",
    ]
    assert lineage_paths(order_graph, "ORDERMGMT.orderReference", "request") == [
        ["CCARE.orderReference", "ESB.orderReference"],
        ["CMOB.orderReference", "ESB.orderReference"],
    ]
    assert {"ESB.customerCategory", "BILLING.billingSegment"}.issubset(
        impact(graph, "CCARE.customerCategory", "request")
    )
    hotspots = {item["field_id"]: item for item in dependency_hotspots(order_graph, "request")}
    assert hotspots["ESB.orderReference"] == {
        "field_id": "ESB.orderReference", "interface_ids": ["INT_02"],
        "upstream_count": 2, "downstream_count": 2, "direct_input_count": 2,
        "direct_fan_out": 2, "dependency_score": 4,
    }
    neighborhood = hotspot_neighborhood(order_graph, "ESB.orderReference", "request")
    assert neighborhood["focus_field"] == "ESB.orderReference"
    assert {node["field_id"] for node in neighborhood["nodes"]} == {
        "CCARE.orderReference", "CMOB.orderReference", "ESB.orderReference",
        "ORDERMGMT.orderReference", "BILLING.orderReference",
    }
    assert next(node for node in neighborhood["nodes"] if node["field_id"] == "ESB.orderReference")["interface_ids"] == ["INT_02"]
    batch = batch_impact(order_graph, ["CCARE.orderReference", "CMOB.orderReference"], "request")
    assert {"ESB.orderReference", "ORDERMGMT.orderReference", "BILLING.orderReference"}.issubset(batch["impacted_fields"])

    result = root_cause(graph, "BILLING.billingSegment", "payload-run-001", "request")
    assert result["divergence_at"] == "NormalizeCustomerCategory"
    assert result["rule"]["id"] == "rule-normalize-category"
    assert result["path_values"][1] == {
        "field_id": "ESB.customerCategory", "expected": "PREMIUM", "actual": "STANDARD",
    }
    assert interface_mismatches(graph, "payload-run-001") == [
        {"field_id": "BILLING.billingSegment", "expected": "PREMIUM_POSTPAID", "actual": "STANDARD_POSTPAID", "stage": "target"},
        {"field_id": "ESB.customerCategory", "expected": "PREMIUM", "actual": "STANDARD", "stage": "esb_output"},
    ]


def test_payload_trace_derives_expected_values_from_prepared_workbook(tmp_path):
    db_path = tmp_path / "payload-trace.db"
    init_db(db_path)
    _load_demo_metadata(db_path)
    _load_workbook(db_path, "INT_01")
    trace = PayloadTrace.model_validate({
        "interface_id": "INT_01", "correlation_id": "payload-run-002", "direction": "request",
        "payloads": [
            {"stage": "source", "system_id": "CCARE", "data": {"customerCategory": "VIP"}},
            {"stage": "esb_output", "system_id": "ESB", "data": {"customerCategory": "STANDARD"}},
            {"stage": "target", "system_id": "BILLING", "data": {"billingSegment": "STANDARD_POSTPAID"}},
        ],
    })
    with get_connection(db_path) as conn:
        parsed = parse_payload_trace(trace, conn)
    expected = {item.field_id: item.value for item in parsed.runtime_values if item.is_expected}
    assert expected["ESB.customerCategory"] == "PREMIUM"
    assert expected["BILLING.billingSegment"] == "PREMIUM_POSTPAID"


def test_extended_interface_workbooks_and_payload_traces_are_importable(tmp_path):
    """Keep the generated AI-RCA evaluation scenarios structurally usable."""
    db_path = tmp_path / "extended-scenarios.db"
    init_db(db_path)
    _load_demo_metadata(db_path)
    for interface_id in EXTENDED_TEST_INTERFACES:
        _load_workbook(db_path, interface_id)

    for interface_id in EXTENDED_TEST_INTERFACES:
        trace_path = SEED_PATH.parent / f"{interface_id.lower()}_payload_trace.json"
        trace = PayloadTrace.model_validate(json.loads(trace_path.read_text(encoding="utf-8")))
        assert trace.interface_id == interface_id
        with get_connection(db_path) as conn:
            parsed = parse_payload_trace(trace, conn)
        expected_observed_fields = sum(len(snapshot.data) for snapshot in trace.payloads)
        assert parsed.observed_field_count == expected_observed_fields
        assert parsed.expected_field_count >= parsed.observed_field_count
        assert not any(warning.startswith("Ignored ") for warning in parsed.warnings)
