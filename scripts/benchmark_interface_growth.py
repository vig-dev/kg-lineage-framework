"""Benchmark graph construction and core queries as metadata grows.

This is a controlled dissertation evaluation harness.  It builds independent
SQLite databases from the versioned seed artefacts, so the application's
``data/metadata.db`` is never modified.  Results are written as a CSV for
analysis and a Markdown table suitable for the evaluation chapter.
"""
from __future__ import annotations

import csv
import json
import platform
import sqlite3
import statistics
import sys
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path


ROOT = Path(__file__).parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.db.connection import get_connection, init_db  # noqa: E402
from app.graph.builder import build_graph  # noqa: E402
from app.graph.engines import batch_impact, impact, lineage, root_cause  # noqa: E402
from app.legacy.mapping_workbook import parse_mapping_workbook  # noqa: E402
from app.legacy.payload_trace import parse_payload_trace  # noqa: E402
from app.models.schemas import PayloadTrace  # noqa: E402


# Six interfaces is included because it matches the currently observed UI case.
LEVELS = (5, 6, 10, 15)
REPEATS = 30
SEED_PATH = ROOT / "data" / "seed" / "telecom_esb.json"
WORKBOOK_DIR = ROOT / "data" / "legacy_artifacts" / "mapping_sheets"
DATABASE_DIR = ROOT / "data" / "evaluation"
RESULT_DIR = ROOT / "docs" / "evaluation"


def insert_records(conn: sqlite3.Connection, table: str, columns: tuple[str, ...], records: list) -> None:
    placeholders = ", ".join("?" for _ in columns)
    conn.executemany(
        f"INSERT OR IGNORE INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
        [tuple(getattr(record, column) for column in columns) for record in records],
    )


def selected_seed(level: int) -> tuple[list[dict], list[dict]]:
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    interfaces = seed["interfaces"][:level]
    participant_ids = {participant["system_id"] for item in interfaces for participant in item["participants"]}
    systems = [item for item in seed["systems"] if item["id"] in participant_ids]
    return systems, interfaces


def populate_database(database_path: Path, level: int) -> None:
    """Populate one isolated database from the first N ordered seed interfaces."""
    if database_path.exists():
        database_path.unlink()
    init_db(database_path)
    systems, interfaces = selected_seed(level)
    with get_connection(database_path) as conn:
        conn.executemany(
            "INSERT INTO systems (id, name, type, description) VALUES (?, ?, ?, ?)",
            [(item["id"], item["name"], item.get("type"), item.get("description")) for item in systems],
        )
        for item in interfaces:
            conn.execute(
                "INSERT INTO interfaces (id, name, protocol, description) VALUES (?, ?, ?, ?)",
                (item["id"], item["name"], item.get("protocol"), item.get("description")),
            )
            conn.executemany(
                "INSERT INTO interface_participants (interface_id, system_id, role) VALUES (?, ?, ?)",
                [(item["id"], participant["system_id"], participant["role"]) for participant in item["participants"]],
            )
        conn.commit()

    for item in interfaces:
        interface_id = item["id"]
        content = BytesIO((WORKBOOK_DIR / f"{interface_id}_Legacy_ESB_Mapping_Sheets.xlsx").read_bytes())
        parsed = parse_mapping_workbook(content, interface_id)
        with get_connection(database_path) as conn:
            insert_records(conn, "fields", ("id", "name", "data_type", "system_id", "description"), parsed.fields)
            insert_records(conn, "transformations", ("id", "name", "interface_id", "sequence_order", "logic_summary"), parsed.transformations)
            insert_records(conn, "rules", ("id", "name", "condition_expr", "action_expr", "transformation_id"), parsed.rules)
            insert_records(conn, "routing_rules", ("id", "interface_id", "condition_expr", "action_expr", "description"), parsed.routing_rules)
            insert_records(
                conn,
                "field_mappings",
                ("id", "source_field_id", "target_field_id", "via_transformation_id", "mapping_type", "source_mandatory", "target_mandatory", "message_leg", "direction"),
                parsed.mappings,
            )
            conn.commit()

    # A fixed, documented mismatch makes RCA query timing comparable at every level.
    trace = PayloadTrace.model_validate({
        "interface_id": "INT_01", "correlation_id": "BENCHMARK-INT01-001", "direction": "request",
        "payloads": [
            {"stage": "source", "system_id": "CCARE", "data": {"customerCategory": "VIP"}},
            {"stage": "esb_output", "system_id": "ESB", "data": {"customerCategory": "STANDARD"}},
            {"stage": "target", "system_id": "BILLING", "data": {"billingSegment": "STANDARD_POSTPAID"}},
        ],
    })
    with get_connection(database_path) as conn:
        parsed = parse_payload_trace(trace, conn)
        conn.executemany(
            "INSERT INTO runtime_values (id, field_id, run_id, value, timestamp, is_expected, stage) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(item.id, item.field_id, item.run_id, item.value, item.timestamp, item.is_expected, item.stage) for item in parsed.runtime_values],
        )
        conn.commit()


def nanoseconds(callable_):
    start = time.perf_counter_ns()
    value = callable_()
    return (time.perf_counter_ns() - start) / 1_000_000, value


def percentile_95(values: list[float]) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round(0.95 * (len(ordered) - 1))))
    return ordered[index]


def summarise(level: int, metric: str, values: list[float], metadata: dict) -> dict:
    return {
        "interface_count": level,
        "system_count": metadata["system_count"],
        "field_count": metadata["field_count"],
        "mapping_count": metadata["mapping_count"],
        "node_count": metadata["node_count"],
        "edge_count": metadata["edge_count"],
        "metric": metric,
        "repeats": len(values),
        "min_ms": round(min(values), 4),
        "median_ms": round(statistics.median(values), 4),
        "mean_ms": round(statistics.fmean(values), 4),
        "p95_ms": round(percentile_95(values), 4),
        "max_ms": round(max(values), 4),
    }


def database_counts(database_path: Path) -> dict:
    with get_connection(database_path) as conn:
        return {
            "system_count": conn.execute("SELECT COUNT(*) FROM systems").fetchone()[0],
            "field_count": conn.execute("SELECT COUNT(*) FROM fields").fetchone()[0],
            "mapping_count": conn.execute("SELECT COUNT(*) FROM field_mappings").fetchone()[0],
        }


def build_as_api_endpoint(conn):
    """Mirror POST /graph/build: one global graph plus every scoped graph."""
    full_graph = build_graph(conn)
    interface_ids = [row["id"] for row in conn.execute("SELECT id FROM interfaces")]
    interface_graphs = {interface_id: build_graph(conn, interface_id) for interface_id in interface_ids}
    return full_graph, interface_graphs


def benchmark_level(level: int) -> list[dict]:
    database_path = DATABASE_DIR / f"metadata_{level:02d}_interfaces.db"
    populate_database(database_path, level)
    metadata = database_counts(database_path)

    # Warm up imports, SQLite pages, and function code before measurement.
    with get_connection(database_path) as conn:
        warm_graph, _ = build_as_api_endpoint(conn)
    lineage(warm_graph, "BILLING.billingSegment", "request")
    impact(warm_graph, "CCARE.customerCategory", "request")
    batch_impact(warm_graph, ["CCARE.orderReference", "CMOB.orderReference"], "request")
    root_cause(warm_graph, "BILLING.billingSegment", "BENCHMARK-INT01-001", "request")

    global_graph_build_values = []
    api_graph_rebuild_values = []
    graph = warm_graph
    for _ in range(REPEATS):
        with get_connection(database_path) as conn:
            elapsed, graph = nanoseconds(lambda: build_graph(conn))
        global_graph_build_values.append(elapsed)
    for _ in range(REPEATS):
        with get_connection(database_path) as conn:
            elapsed, (graph, _) = nanoseconds(lambda: build_as_api_endpoint(conn))
        api_graph_rebuild_values.append(elapsed)
    metadata["node_count"] = graph.number_of_nodes()
    metadata["edge_count"] = graph.number_of_edges()

    query_definitions = {
        "lineage_query": lambda: lineage(graph, "BILLING.billingSegment", "request"),
        "impact_query": lambda: impact(graph, "CCARE.customerCategory", "request"),
        "batch_impact_query": lambda: batch_impact(graph, ["CCARE.orderReference", "CMOB.orderReference"], "request"),
        "rca_query": lambda: root_cause(graph, "BILLING.billingSegment", "BENCHMARK-INT01-001", "request"),
    }
    rows = [
        summarise(level, "global_graph_build", global_graph_build_values, metadata),
        summarise(level, "api_graph_rebuild", api_graph_rebuild_values, metadata),
    ]
    for name, operation in query_definitions.items():
        values = [nanoseconds(operation)[0] for _ in range(REPEATS)]
        rows.append(summarise(level, name, values, metadata))
    return rows


def write_results(rows: list[dict]) -> tuple[Path, Path]:
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    # Keep endpoint-equivalent results separate from the earlier global-only run.
    csv_path = RESULT_DIR / "interface_growth_api_equivalent_benchmark.csv"
    markdown_path = RESULT_DIR / "interface_growth_api_equivalent_benchmark.md"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Interface-growth benchmark results",
        "",
        f"Generated: {generated_at}",
        "",
        f"This controlled experiment uses the first {', '.join(str(level) for level in LEVELS)} interfaces in the versioned telecom seed. "
        "Each level is loaded into a separate SQLite database under `data/evaluation/`; the active application database is not changed.",
        "",
        f"- Repetitions per metric: {REPEATS} (after one warm-up run)",
        "- Timing clock: Python `time.perf_counter_ns()`",
        "- `global_graph_build`: one global in-memory NetworkX graph from SQLite metadata",
        "- `api_graph_rebuild`: the same full-graph plus per-interface graph work performed by `POST /graph/build`; HTTP/network/browser overhead is excluded",
        "- Query direction: request",
        "- RCA input: the same controlled INT_01 mismatch at each level",
        f"- Host: {platform.platform()}; Python {platform.python_version()}",
        "",
        "| Interfaces | Fields | Mappings | Graph nodes | Graph edges | Metric | Median (ms) | p95 (ms) | Mean (ms) |",
        "|---:|---:|---:|---:|---:|---|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['interface_count']} | {row['field_count']} | {row['mapping_count']} | {row['node_count']} | "
            f"{row['edge_count']} | {row['metric']} | {row['median_ms']:.4f} | {row['p95_ms']:.4f} | {row['mean_ms']:.4f} |"
        )
    lines.extend([
        "",
        "Interpretation: these timings demonstrate prototype behaviour on controlled synthetic metadata, not production ESB throughput or runtime-log processing capacity.",
    ])
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return csv_path, markdown_path


def main():
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    rows = [row for level in LEVELS for row in benchmark_level(level)]
    csv_path, markdown_path = write_results(rows)
    print(csv_path)
    print(markdown_path)


if __name__ == "__main__":
    main()
