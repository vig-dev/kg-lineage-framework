"""Create ten transformation-rich ESB test workbooks and payload-trace seeds.

The scenarios intentionally share a uniform mapping shape so test automation can
exercise direct, derived, and conditional mappings across different business
domains without needing executable production transformation code.
"""
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).parents[1]
WORKBOOK_DIR = ROOT / "data" / "legacy_artifacts" / "mapping_sheets"
SEED_DIR = ROOT / "data" / "seed"
HEADERS = ["Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)", "Target Mandatory(Y/N)"]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]

# Each scenario has a business-specific identifier and subject, while retaining
# a comparable mixture of simple and non-trivial transformations for test runs.
SCENARIOS = [
    ("INT_10", "Customer Address Validation", "CCARE", "CUSTOMER360", "addressChangeId", "address update"),
    ("INT_11", "Refund Payment Posting", "DIGITALSALES", "BILLING", "refundId", "refund posting"),
    ("INT_12", "SIM Replacement Order", "CMOB", "ORDERMGMT", "replacementRequestId", "SIM replacement"),
    ("INT_13", "Billing Adjustment Submission", "CCARE", "BILLING", "adjustmentRequestId", "billing adjustment"),
    ("INT_14", "Field Appointment Booking", "CMOB", "FSM", "appointmentRequestId", "field appointment"),
    ("INT_15", "Partner Consent Synchronisation", "PARTNERPORTAL", "CRM", "consentUpdateId", "consent update"),
    ("INT_16", "Customer Event Publication", "CRM", "APIM", "customerEventId", "customer event"),
    ("INT_17", "Service Suspension Request", "CCARE", "PROVISIONING", "suspensionRequestId", "service suspension"),
    ("INT_18", "Partner Service Location Update", "PARTNERPORTAL", "CUSTOMER360", "locationUpdateId", "service location update"),
    ("INT_19", "Order Fulfilment Status Update", "ORDERMGMT", "DIGITALSALES", "fulfilmentUpdateId", "fulfilment update"),
]


def format_sheet(sheet):
    header_fill = PatternFill("solid", fgColor="1F4E78")
    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    for index, width in enumerate([31, 31, 58, 23, 23], start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def add_mapping_sheet(workbook, title, source_system, target_system, mappings):
    sheet = workbook.create_sheet(title)
    sheet.append(HEADERS)
    for source, target, rule, source_required, target_required in mappings:
        sheet.append([f"{source_system}.{source}", f"{target_system}.{target}", rule, source_required, target_required])
    format_sheet(sheet)


def request_mappings(record_id):
    """Return source-to-canonical ESB mappings with all supported rule classes."""
    return [
        (record_id, record_id, "Direct copy", "Y", "Y"),
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("submittedAt", "submittedAtUtc", "Convert local timestamp to ISO-8601 UTC", "Y", "Y"),
        ("amountMinor", "amount", "Convert minor currency units to decimal amount", "Y", "Y"),
        ("statusCode", "status", "Map source status code to canonical status", "Y", "Y"),
        ("priorityCode", "priority", "if HIGH, set URGENT; otherwise copy priorityCode.", "Y", "Y"),
        ("comment", "comment", "Only when comment is present; normalize uppercase", "N", "N"),
    ]


def target_mappings(record_id):
    return [
        (record_id, record_id, "Direct copy", "Y", "Y"),
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("submittedAtUtc", "effectiveAt", "Direct copy", "Y", "Y"),
        ("amount", "amount", "Direct copy", "Y", "Y"),
        ("status", "status", "Direct copy", "Y", "Y"),
        ("priority", "priority", "Direct copy", "Y", "Y"),
        ("comment", "comment", "Direct copy", "N", "N"),
    ]


RESPONSE_MAPPINGS = [
    ("acknowledgementId", "acknowledgementId", "Direct copy", "Y", "Y"),
    ("processingStatus", "processingStatus", "Map target acknowledgement to canonical status", "Y", "Y"),
    ("correlationId", "correlationId", "Direct copy", "Y", "Y"),
]


def create_workbook(interface_id, name, source, target, record_id, subject):
    workbook = Workbook()
    workbook.remove(workbook.active)
    add_mapping_sheet(workbook, f"{source}-ESB Request", source, "ESB", request_mappings(record_id))
    add_mapping_sheet(workbook, f"ESB-{target} Request", "ESB", target, target_mappings(record_id))
    add_mapping_sheet(workbook, f"{target}-ESB Response", target, "ESB", RESPONSE_MAPPINGS)
    add_mapping_sheet(workbook, f"ESB-{source} Response", "ESB", source, RESPONSE_MAPPINGS)

    routing = workbook.create_sheet("Routing Rules")
    routing.append(ROUTING_HEADERS)
    routing.append(["R01", "priorityCode = HIGH", "Apply urgent processing", f"Prioritise a high-priority {subject}"])
    routing.append(["R02", "statusCode = REJECTED", "Return a rejection acknowledgement", f"Stop invalid {subject} processing"])
    routing.append(["R03", "amountMinor <= 0", "Route to validation exception queue", f"Prevent a non-positive amount in the {subject}"])
    format_sheet(routing)

    output = WORKBOOK_DIR / f"{interface_id}_Legacy_ESB_Mapping_Sheets.xlsx"
    workbook.save(output)
    return output


def create_payload_trace(interface_id, source, target, record_id, index):
    suffix = f"{index:02d}01"
    source_data = {
        record_id: f"{interface_id}-REQ-{suffix}",
        "customerId": f"CUST-{10000 + index}",
        "submittedAt": "2026-10-23T18:50:00+05:30",
        "amountMinor": str(10000 + (index * 725)),
        "statusCode": "NEW",
        "priorityCode": "HIGH",
        "comment": f"test scenario {interface_id}",
    }
    esb_data = {
        record_id: source_data[record_id],
        "customerId": source_data["customerId"],
        "submittedAtUtc": "2026-10-23T13:20:00Z",
        "amount": f"{int(source_data['amountMinor']) / 100:.2f}",
        "status": "OPEN",
        "priority": "URGENT",
        "comment": source_data["comment"].upper(),
    }
    target_data = {
        record_id: esb_data[record_id],
        "customerId": esb_data["customerId"],
        "effectiveAt": esb_data["submittedAtUtc"],
        "amount": esb_data["amount"],
        "status": esb_data["status"],
        "priority": esb_data["priority"],
        "comment": esb_data["comment"],
    }
    trace = {
        "interface_id": interface_id,
        "correlation_id": f"{interface_id}-TEST-{suffix}",
        "direction": "request",
        "payloads": [
            {"stage": "source", "system_id": source, "timestamp": "2026-10-23T13:20:00Z", "data": source_data},
            {"stage": "esb_output", "system_id": "ESB", "timestamp": "2026-10-23T13:20:01Z", "data": esb_data},
            {"stage": "target", "system_id": target, "timestamp": "2026-10-23T13:20:02Z", "data": target_data},
        ],
    }
    output = SEED_DIR / f"{interface_id.lower()}_payload_trace.json"
    output.write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
    return output


def main():
    WORKBOOK_DIR.mkdir(parents=True, exist_ok=True)
    SEED_DIR.mkdir(parents=True, exist_ok=True)
    for index, scenario in enumerate(SCENARIOS, start=10):
        interface_id, name, source, target, record_id, subject = scenario
        print(create_workbook(interface_id, name, source, target, record_id, subject))
        print(create_payload_trace(interface_id, source, target, record_id, index))


if __name__ == "__main__":
    main()
