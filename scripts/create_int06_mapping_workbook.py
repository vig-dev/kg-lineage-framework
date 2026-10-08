"""Create the prepared legacy mapping workbook for INT_06."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


HEADERS = ["Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)", "Target Mandatory(Y/N)"]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]
OUTPUT = Path(__file__).parents[1] / "data" / "legacy_artifacts" / "mapping_sheets" / "INT_06_Legacy_ESB_Mapping_Sheets.xlsx"

REQUEST_FIELDS = [
    ("customerId", "Direct copy", "Y", "Y"),
    ("msisdn", "Normalise to E.164 format", "Y", "Y"),
    ("profileEventId", "Direct copy", "Y", "Y"),
    ("eventType", "Map CRM event to API event name", "Y", "Y"),
    ("eventTimestamp", "Convert to ISO-8601 UTC timestamp", "Y", "Y"),
    ("customerStatus", "Map CRM status to public API status", "Y", "Y"),
    ("customerSegment", "Map CRM segment to API segment", "N", "N"),
    ("preferredLanguage", "Map language name to ISO-639-1 code", "N", "N"),
    ("emailAddress", "Mask local part when privacy setting is enabled", "N", "N"),
    ("marketingConsent", "Convert Y/N to boolean", "Y", "Y"),
    ("serviceConsent", "Convert Y/N to boolean", "Y", "Y"),
    ("consentEffectiveDate", "Format as YYYY-MM-DD", "Y", "Y"),
    ("accountNumber", "Mask all but final four digits", "N", "N"),
    ("sourceSystem", "Set to CRM", "Y", "Y"),
    ("correlationId", "Direct copy", "Y", "Y"),
    ("publishedBy", "Set to ESB", "Y", "Y"),
]

RESPONSE_FIELDS = [
    ("profileEventId", "Direct copy", "Y", "Y"),
    ("customerId", "Direct copy", "Y", "Y"),
    ("publicationStatus", "Map APIM acknowledgement to ESB status", "Y", "Y"),
    ("httpStatusCode", "Direct copy", "Y", "Y"),
    ("errorCode", "Direct copy when present", "N", "N"),
    ("errorDescription", "Direct copy when present", "N", "N"),
    ("publishedTimestamp", "Convert to ISO-8601 UTC timestamp", "Y", "Y"),
    ("correlationId", "Direct copy", "Y", "Y"),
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
    for index, width in enumerate([31, 31, 47, 23, 23], start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def add_mapping_sheet(workbook, title, source_system, target_system, fields):
    sheet = workbook.create_sheet(title)
    sheet.append(HEADERS)
    for field, rule, source_required, target_required in fields:
        sheet.append([f"{source_system}.{field}", f"{target_system}.{field}", rule, source_required, target_required])
    format_sheet(sheet)


def main():
    workbook = Workbook()
    workbook.remove(workbook.active)
    add_mapping_sheet(workbook, "CRM-ESB Request", "CRM", "ESB", REQUEST_FIELDS)
    add_mapping_sheet(workbook, "ESB-APIM Request", "ESB", "APIM", REQUEST_FIELDS)
    add_mapping_sheet(workbook, "APIM-ESB Response", "APIM", "ESB", RESPONSE_FIELDS)
    add_mapping_sheet(workbook, "ESB-CRM Response", "ESB", "CRM", RESPONSE_FIELDS)
    routing = workbook.create_sheet("Routing Rules")
    routing.append(ROUTING_HEADERS)
    routing.append(["R01", "eventType = CUSTOMER_PROFILE_UPDATED", "Publish CustomerProfileUpdated event through APIM", "Expose an approved customer profile event to API consumers"])
    routing.append(["R02", "marketingConsent = false", "Mask emailAddress and accountNumber before publication", "Protect customer privacy in the API-facing payload"])
    routing.append(["R03", "customerStatus = INACTIVE", "Publish deactivation event only", "Prevent active-profile updates for inactive customers"])
    routing.append(["R04", "customerId is missing", "Reject with validation response", "Prevent an uncorrelated API publication"])
    format_sheet(routing)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
