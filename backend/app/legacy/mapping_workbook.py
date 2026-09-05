"""Turn legacy ESB mapping workbooks into metadata records."""
from dataclasses import dataclass
from io import BytesIO
import re

from openpyxl import load_workbook

from app.models.schemas import Field, FieldMapping, RoutingRule, Rule, Transformation

HEADERS = ["Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)", "Target Mandatory(Y/N)"]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]


@dataclass
class ParsedWorkbook:
    fields: list[Field]
    transformations: list[Transformation]
    rules: list[Rule]
    routing_rules: list[RoutingRule]
    mappings: list[FieldMapping]


def _split_field(field_id: str) -> tuple[str, str]:
    if "." not in field_id:
        raise ValueError(f"Field {field_id!r} must use the SYSTEM.fieldName format")
    return tuple(field_id.split(".", 1))


def _mapping_type(rule: str) -> str:
    text = rule.lower()
    if "if " in text or "only when" in text or "only for" in text:
        return "conditional"
    if any(word in text for word in ("map ", "lookup", "convert", "normalize", "format")):
        return "derived"
    return "direct"


def _safe_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_").upper()


def _direction(sheet_name: str) -> str:
    """Use the mapping-sheet tab name to identify message direction."""
    return "response" if sheet_name.lower().endswith("response") else "request"


def _legacy_ids(interface_id: str, sheet_name: str, row_number: int, source: str, target: str) -> tuple[str, str, str]:
    """Keep the main RCA example IDs easy to read."""
    known_ids = {
        ("CCARE.customerCategory", "ESB.customerCategory"): (
            "NormalizeCustomerCategory", "rule-normalize-category", "map-001"
        ),
        ("ESB.customerCategory", "BILLING.billingSegment"): (
            "AssignBillingSegment", "rule-assign-segment", "map-002"
        ),
    }
    if (source, target) in known_ids:
        return known_ids[(source, target)]
    transform_id = f"{interface_id}_{_safe_id(sheet_name)}_{row_number:02d}"
    return transform_id, f"RULE_{transform_id}", f"MAP_{transform_id}"


def parse_mapping_workbook(content: BytesIO, interface_id: str) -> ParsedWorkbook:
    """Read mapping tabs. Blank Source cells are documented but not mapped."""
    workbook = load_workbook(content, read_only=True, data_only=True)
    fields: dict[str, Field] = {}
    transformations: list[Transformation] = []
    rules: list[Rule] = []
    routing_rules: list[RoutingRule] = []
    mappings: list[FieldMapping] = []
    for sheet in workbook.worksheets:
        if sheet.title == "Routing Rules":
            header = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
            if header != ROUTING_HEADERS:
                raise ValueError("Routing Rules sheet does not use the required columns")
            for rule_id, condition, action, purpose in sheet.iter_rows(min_row=2, values_only=True):
                routing_rules.append(RoutingRule(id=f"{interface_id}_{rule_id}", interface_id=interface_id, condition_expr=str(condition), action_expr=str(action), description=str(purpose)))
            continue
        header = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
        if header != HEADERS:
            raise ValueError(f"Sheet {sheet.title!r} does not use the required mapping-sheet columns")
        for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            source, target, rule, source_required, target_required = row
            if not target:
                continue
            target_system, target_name = _split_field(str(target))
            fields.setdefault(str(target), Field(id=str(target), name=target_name, data_type="string", system_id=target_system))
            if not source:
                continue
            source_system, source_name = _split_field(str(source))
            fields.setdefault(str(source), Field(id=str(source), name=source_name, data_type="string", system_id=source_system))
            transform_id, rule_id, mapping_id = _legacy_ids(interface_id, sheet.title, row_number, str(source), str(target))
            name = f"Map {source_name} to {target_name}"
            transformations.append(Transformation(id=transform_id, name=name, interface_id=interface_id, sequence_order=len(transformations) + 1, logic_summary=str(rule or "Direct copy")))
            rules.append(Rule(id=rule_id, name=name, action_expr=str(rule or "Direct copy"), transformation_id=transform_id))
            mappings.append(FieldMapping(
                id=mapping_id, source_field_id=str(source), target_field_id=str(target),
                via_transformation_id=transform_id, mapping_type=_mapping_type(str(rule or "")),
                source_mandatory=str(source_required).upper() == "Y",
                target_mandatory=str(target_required).upper() == "Y",
                message_leg=sheet.title, direction=_direction(sheet.title),
            ))
    return ParsedWorkbook(list(fields.values()), transformations, rules, routing_rules, mappings)
