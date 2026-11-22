"""Turn captured POST /graph/build responses into dissertation-ready results."""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).parents[1]
INPUT = ROOT / "backend" / "tests" / "test results 6 INT.json"
OUTPUT_DIR = ROOT / "docs" / "evaluation"
REQUIRED_FIELDS = (
    "node_count", "edge_count", "build_time_ms", "global_graph_build_ms",
    "interface_graph_build_ms", "interface_graph_count", "runtime_value_count",
)
TIMING_FIELDS = (
    ("build_time_ms", "Total POST /graph/build execution"),
    ("global_graph_build_ms", "Global graph construction"),
    ("interface_graph_build_ms", "All interface-scoped graph construction"),
)


def read_concatenated_json(path: Path) -> list[dict]:
    """Read adjacent JSON response objects without requiring the user to reformat them."""
    text = path.read_text(encoding="utf-8")
    decoder = json.JSONDecoder()
    position = 0
    rows = []
    while position < len(text):
        while position < len(text) and text[position].isspace():
            position += 1
        if position == len(text):
            break
        row, position = decoder.raw_decode(text, position)
        missing = set(REQUIRED_FIELDS) - set(row)
        if missing:
            raise ValueError(f"Response {len(rows) + 1} is missing: {sorted(missing)}")
        rows.append(row)
    if not rows:
        raise ValueError("No JSON response objects were found")
    return rows


def p95_nearest_rank(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def metrics(rows: list[dict], field: str) -> dict[str, float]:
    values = [float(row[field]) for row in rows]
    return {
        "minimum": min(values),
        "median": statistics.median(values),
        "mean": statistics.fmean(values),
        "standard_deviation": statistics.stdev(values) if len(values) > 1 else 0.0,
        "p95": p95_nearest_rank(values),
        "maximum": max(values),
    }


def write_csv(rows: list[dict], output_stem: str) -> Path:
    output = OUTPUT_DIR / f"{output_stem}_samples.csv"
    columns = ["sample", *REQUIRED_FIELDS, "other_overhead_ms"]
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for number, row in enumerate(rows, start=1):
            writer.writerow({
                "sample": number,
                **{field: row[field] for field in REQUIRED_FIELDS},
                "other_overhead_ms": round(
                    row["build_time_ms"] - row["global_graph_build_ms"] - row["interface_graph_build_ms"], 3,
                ),
            })
    return output


def write_report(rows: list[dict], output_stem: str, input_path: Path) -> Path:
    interface_counts = {row["interface_graph_count"] for row in rows}
    if len(interface_counts) != 1:
        raise ValueError(f"Expected one interface count per input file, found {sorted(interface_counts)}")
    interface_count = interface_counts.pop()
    output = OUTPUT_DIR / f"{output_stem}_report.md"
    summary = {field: metrics(rows, field) for field, _ in TIMING_FIELDS}
    total_mean = summary["build_time_ms"]["mean"]
    global_share = summary["global_graph_build_ms"]["mean"] / total_mean * 100
    scoped_share = summary["interface_graph_build_ms"]["mean"] / total_mean * 100
    residual_values = [
        row["build_time_ms"] - row["global_graph_build_ms"] - row["interface_graph_build_ms"]
        for row in rows
    ]
    constants = {
        field: sorted({row[field] for row in rows})
        for field in ("node_count", "edge_count", "interface_graph_count", "runtime_value_count")
    }
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# Graph-build performance report: {interface_count} interfaces",
        "",
        f"Generated: {generated_at}",
        "",
        "## Experiment definition",
        "",
        "This report analyses 20 captured JSON responses from the backend `POST /graph/build` endpoint. "
        "The endpoint timing is backend execution time, not browser or network latency.",
        "",
        f"- Source capture: `{input_path.name}`",
        f"- Samples: {len(rows)}; all supplied observations were retained because no warm-up designation was provided.",
        f"- Interfaces: {constants['interface_graph_count'][0]}",
        f"- Global graph: {constants['node_count'][0]} nodes and {constants['edge_count'][0]} edges",
        f"- Runtime observations stored: {constants['runtime_value_count'][0]}",
        "- Percentile method: nearest-rank p95, i.e. the 19th ordered value of 20 samples.",
        "",
        "## Results",
        "",
        "| Metric | Minimum (ms) | Median (ms) | Mean (ms) | Std. dev. (ms) | p95 (ms) | Maximum (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for field, name in TIMING_FIELDS:
        item = summary[field]
        lines.append(
            f"| {name} | {item['minimum']:.3f} | {item['median']:.3f} | {item['mean']:.3f} | "
            f"{item['standard_deviation']:.3f} | {item['p95']:.3f} | {item['maximum']:.3f} |"
        )
    lines.extend([
        "",
        "## Interpretation",
        "",
        f"The mean total graph-build time was **{total_mean:.3f} ms** and the median was **{summary['build_time_ms']['median']:.3f} ms**. "
        f"Interface-scoped graph construction accounted for approximately **{scoped_share:.1f}%** of the mean total time, "
        f"while global graph construction accounted for **{global_share:.1f}%**.",
        "",
        f"Timing variation was material: the total build time ranged from **{summary['build_time_ms']['minimum']:.3f} ms** to "
        f"**{summary['build_time_ms']['maximum']:.3f} ms**, with a nearest-rank p95 of **{summary['build_time_ms']['p95']:.3f} ms**. "
        "This should be reported as controlled prototype behaviour on the stated machine and dataset, not as a production ESB throughput claim.",
        "",
        f"The mean residual overhead outside the two measured graph-construction phases was **{statistics.fmean(residual_values):.3f} ms**. "
        "It includes connection setup, interface-ID lookup, runtime-value count lookup, and response preparation.",
        "",
        "## Reproducibility notes",
        "",
        "Record the CPU, RAM, operating system, Docker/non-Docker execution mode, Python version, and whether other applications were active when presenting these results. "
        "Use the companion CSV for charts or appendices.",
    ])
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output


def main():
    parser = argparse.ArgumentParser(description="Create a graph-build report from concatenated endpoint JSON responses")
    parser.add_argument("--input", type=Path, default=INPUT, help="Captured /graph/build response file")
    arguments = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = read_concatenated_json(arguments.input)
    interface_counts = {row["interface_graph_count"] for row in rows}
    if len(interface_counts) != 1:
        raise ValueError(f"Expected one interface count per input file, found {sorted(interface_counts)}")
    output_stem = f"graph_build_{interface_counts.pop()}_interface"
    print(write_csv(rows, output_stem))
    print(write_report(rows, output_stem, arguments.input))


if __name__ == "__main__":
    main()
