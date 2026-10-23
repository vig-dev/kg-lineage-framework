"""Create the four-source-to-one-target legacy mapping workbook for INT_07."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


HEADERS = ["Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)", "Target Mandatory(Y/N)"]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]
OUTPUT = Path(__file__).parents[1] / "data" / "legacy_artifacts" / "mapping_sheets" / "INT_07_Legacy_ESB_Mapping_Sheets.xlsx"

SOURCE_MAPPINGS = {
    "CCARE": [
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("customerStatus", "customerStatus", "Map Customer Care status to canonical status", "Y", "Y"),
        ("contactNumber", "mobileNumber", "Normalise to E.164 format", "N", "N"),
    ],
    "CMOB": [
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("emailAddress", "emailAddress", "Trim whitespace and lowercase", "N", "N"),
        ("preferredLanguage", "preferredLanguage", "Map language name to ISO-639-1 code", "N", "N"),
    ],
    "CRM": [
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("customerSegment", "customerSegment", "Map CRM segment to canonical segment", "N", "N"),
        ("marketingConsent", "marketingConsent", "Convert Y/N to boolean", "Y", "Y"),
    ],
    "PARTNERPORTAL": [
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("partnerReference", "partnerReference", "Direct copy", "N", "N"),
        ("serviceAddress", "serviceAddress", "Standardise address line breaks", "N", "N"),
    ],
}

TARGET_MAPPINGS = [
    ("customerId", "customerId", "Direct copy", "Y", "Y"),
    ("customerStatus", "customerStatus", "Direct copy", "Y", "Y"),
    ("mobileNumber", "mobileNumber", "Direct copy", "N", "N"),
    ("emailAddress", "emailAddress", "Direct copy", "N", "N"),
    ("preferredLanguage", "preferredLanguage", "Direct copy", "N", "N"),
    ("customerSegment", "customerSegment", "Direct copy", "N", "N"),
    ("marketingConsent", "marketingConsent", "Direct copy", "Y", "Y"),
    ("partnerReference", "partnerReference", "Direct copy", "N", "N"),
    ("serviceAddress", "serviceAddress", "Direct copy", "N", "N"),
]

RESPONSE_MAPPINGS = [
    ("customerId", "customerId", "Direct copy", "Y", "Y"),
    ("consolidationStatus", "consolidationStatus", "Map Customer 360 status to ESB acknowledgement", "Y", "Y"),
    ("goldenRecordId", "goldenRecordId", "Direct copy", "Y", "Y"),
    ("correlationId", "correlationId", "Direct copy", "Y", "Y"),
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
    for index, width in enumerate([31, 31, 52, 23, 23], start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def add_mapping_sheet(workbook, title, source_system, target_system, mappings):
    sheet = workbook.create_sheet(title)
    sheet.append(HEADERS)
    for source, target, rule, source_required, target_required in mappings:
        sheet.append([f"{source_system}.{source}", f"{target_system}.{target}", rule, source_required, target_required])
    format_sheet(sheet)


def main():
    workbook = Workbook()
    workbook.remove(workbook.active)
    for source_system, mappings in SOURCE_MAPPINGS.items():
        add_mapping_sheet(workbook, f"{source_system}-ESB Request", source_system, "ESB", mappings)
    add_mapping_sheet(workbook, "ESB-CUSTOMER360 Request", "ESB", "CUSTOMER360", TARGET_MAPPINGS)
    add_mapping_sheet(workbook, "CUSTOMER360-ESB Response", "CUSTOMER360", "ESB", RESPONSE_MAPPINGS)
    add_mapping_sheet(workbook, "ESB-CCARE Response", "ESB", "CCARE", RESPONSE_MAPPINGS)

    routing = workbook.create_sheet("Routing Rules")
    routing.append(ROUTING_HEADERS)
    routing.append(["R01", "customerId is missing", "Reject the consolidation request", "Prevent creation of an uncorrelated golden record"])
    routing.append(["R02", "marketingConsent = false", "Suppress marketing attributes in the golden record", "Respect customer consent"])
    routing.append(["R03", "customerStatus = INACTIVE", "Mark the golden record as inactive", "Prevent downstream activation for inactive customers"])
    routing.append(["R04", "partnerReference is present", "Attach partner identity to the golden record", "Retain the partner-system cross-reference"])
    format_sheet(routing)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
