"""Normalise one source/ESB/target payload-trace JSON document for RCA."""
from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from app.models.schemas import PayloadTrace, RuntimeValue


@dataclass
class ParsedPayloadTrace:
    run_id: str
    runtime_values: list[RuntimeValue]
    observed_field_count: int
    expected_field_count: int
    warnings: list[str]


def _value_id(run_id: str, field_id: str, is_expected: bool) -> str:
    digest = sha256(f"{run_id}|{field_id}|{is_expected}".encode()).hexdigest()[:16]
    return f"trace_{digest}"


def _rule_output(rule: dict[str, Any] | None, input_value: Any) -> tuple[Any | None, str | None]:
    """Evaluate only simple documented equality rules; never execute workbook text."""
    if not rule:
        return None, "no executable rule is documented"
    condition = (rule.get("condition_expr") or "").strip()
    action = (rule.get("action_expr") or "").strip()
    condition_match = re.fullmatch(r"[\w.]+\s*==\s*['\"]([^'\"]*)['\"]", condition)
    action_match = re.fullmatch(r"[\w.]+\s*=\s*['\"]([^'\"]*)['\"]", action)
    legacy_match = re.fullmatch(
        r"if\s+([^,;]+),\s*set\s+([^;]+);\s*otherwise\s+(copy(?:\s+\w+)*|(?:set\s+)?[^.]+)\.?",
        action, re.IGNORECASE,
    )
    if legacy_match:
        match_value, matched_output, otherwise = legacy_match.groups()
        if str(input_value).strip().lower() == match_value.strip().lower():
            return matched_output.strip(), None
        if otherwise.lower().startswith("copy"):
            return input_value, None
        return re.sub(r"^set\s+", "", otherwise, flags=re.IGNORECASE).strip(), None
    if not action_match or (condition and not condition_match):
        return None, "rule is not a supported equality-to-literal transformation"
    if condition_match and str(input_value) != condition_match.group(1):
        return None, "rule condition does not match the upstream expected value"
    return action_match.group(1), None


def parse_payload_trace(trace: PayloadTrace, conn) -> ParsedPayloadTrace:
    """Create expected/actual observations from a single correlated payload trace."""
    known_fields = {
        row["id"] for row in conn.execute("SELECT id FROM fields")
    }
    participants = {
        row["system_id"] for row in conn.execute(
            "SELECT system_id FROM interface_participants WHERE interface_id = ?", (trace.interface_id,)
        )
    }
    actual: dict[str, tuple[Any, str, str | None]] = {}
    warnings: list[str] = []
    for snapshot in trace.payloads:
        if snapshot.system_id not in participants:
            raise ValueError(f"{snapshot.system_id!r} does not participate in interface {trace.interface_id!r}")
        for name, value in snapshot.data.items():
            field_id = f"{snapshot.system_id}.{name}"
            if field_id not in known_fields:
                warnings.append(f"Ignored {field_id}: it is not defined in the metadata repository")
                continue
            if field_id in actual and actual[field_id][0] != value:
                raise ValueError(f"Payload trace contains conflicting values for {field_id!r}; provide one observed value per field/run")
            actual[field_id] = (value, snapshot.stage, snapshot.timestamp)
    if not actual:
        raise ValueError("Payload trace contains no fields defined for this project")

    mappings = [
        dict(row) for row in conn.execute(
            "SELECT fm.*, r.condition_expr, r.action_expr FROM field_mappings fm "
            "JOIN transformations t ON t.id = fm.via_transformation_id "
            "LEFT JOIN rules r ON r.transformation_id = t.id "
            "WHERE t.interface_id = ? AND fm.direction = ? "
            "ORDER BY t.sequence_order, fm.id",
            (trace.interface_id, trace.direction),
        )
    ]
    expected = {field_id: value for field_id, (value, _, _) in actual.items()}
    for mapping in mappings:
        source = mapping["source_field_id"]
        target = mapping["target_field_id"]
        if source not in expected:
            continue
        if mapping["mapping_type"] == "direct":
            expected[target] = expected[source]
            continue
        output, warning = _rule_output(mapping, expected[source])
        if output is None:
            warnings.append(f"Could not derive expected {target} from {source}: {warning}")
        else:
            expected[target] = output

    values: list[RuntimeValue] = []
    for field_id, expected_value in expected.items():
        values.append(RuntimeValue(
            id=_value_id(trace.correlation_id, field_id, True), field_id=field_id,
            run_id=trace.correlation_id, value=str(expected_value), is_expected=True,
        ))
    for field_id, (actual_value, stage, timestamp) in actual.items():
        values.append(RuntimeValue(
            id=_value_id(trace.correlation_id, field_id, False), field_id=field_id,
            run_id=trace.correlation_id, value=str(actual_value), timestamp=timestamp,
            is_expected=False, stage=stage,
        ))
    return ParsedPayloadTrace(
        run_id=trace.correlation_id, runtime_values=values,
        observed_field_count=len(actual), expected_field_count=len(expected), warnings=warnings,
    )
