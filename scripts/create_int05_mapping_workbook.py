"""Create the prepared legacy mapping workbook for INT_05."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


HEADERS = ["Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)", "Target Mandatory(Y/N)"]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]
OUTPUT = Path(__file__).parents[1] / "data" / "legacy_artifacts" / "mapping_sheets" / "INT_05_Legacy_ESB_Mapping_Sheets.xlsx"

REQUEST_FIELDS = [
    ("customerId", "Direct copy", "Y", "Y"),
    ("msisdn", "Normalise to E.164 format", "Y", "Y"),
    ("contactPreferenceId", "Direct copy", "Y", "Y"),
    ("preferredContactChannel", "Map EMAIL/SMS/VOICE to ESB channel code", "Y", "Y"),
    ("emailAddress", "Trim whitespace; copy when channel is EMAIL", "N", "N"),
    ("alternateMsisdn", "Normalise to E.164 when provided", "N", "N"),
    ("preferredLanguage", "Map language name to ISO-639-1 code", "N", "N"),
    ("contactStartTime", "Convert local time to HH:mm format", "N", "N"),
    ("contactEndTime", "Convert local time to HH:mm format", "N", "N"),
    ("marketingConsent", "Convert Y/N to boolean", "Y", "Y"),
    ("serviceConsent", "Convert Y/N to boolean", "Y", "Y"),
    ("consentEffectiveDate", "Format as YYYY-MM-DD", "Y", "Y"),
    ("consentExpiryDate", "Format as YYYY-MM-DD when present", "N", "N"),
    ("customerSegment", "Map CRM segment to CCARE segment", "N", "N"),
    ("updatedBy", "Direct copy", "Y", "Y"),
    ("lastUpdatedTimestamp", "Convert to ISO-8601 UTC timestamp", "Y", "Y"),
]

RESPONSE_FIELDS = [
    ("customerId", "Direct copy", "Y", "Y"),
    ("contactPreferenceId", "Direct copy", "Y", "Y"),
    ("updateStatus", "Map CCARE status to ESB response status", "Y", "Y"),
    ("statusReasonCode", "Direct copy when available", "N", "N"),
    ("statusReasonDescription", "Direct copy when available", "N", "N"),
    ("effectiveTimestamp", "Convert to ISO-8601 UTC timestamp", "Y", "Y"),
    ("correlationId", "Direct copy", "Y", "Y"),
    ("processedBy", "Direct copy", "Y", "Y"),
]


def add_mapping_sheet(workbook, title, source_system, target_system, fields):
    sheet = workbook.create_sheet(title)
    sheet.append(HEADERS)
    for field, rule, source_required, target_required in fields:
        sheet.append([f"{source_system}.{field}", f"{target_system}.{field}", rule, source_required, target_required])
    format_sheet(sheet)


def format_sheet(sheet):
    header_fill = PatternFill("solid", fgColor="1F4E78")
    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    widths = [31, 31, 47, 23, 23]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def main():
    workbook = Workbook()
    workbook.remove(workbook.active)
    add_mapping_sheet(workbook, "CRM-ESB Request", "CRM", "ESB", REQUEST_FIELDS)
    add_mapping_sheet(workbook, "ESB-CCARE Request", "ESB", "CCARE", REQUEST_FIELDS)
    add_mapping_sheet(workbook, "CCARE-ESB Response", "CCARE", "ESB", RESPONSE_FIELDS)
    add_mapping_sheet(workbook, "ESB-CRM Response", "ESB", "CRM", RESPONSE_FIELDS)

    routing = workbook.create_sheet("Routing Rules")
    routing.append(ROUTING_HEADERS)
    routing.append(["R01", "preferredContactChannel = EMAIL", "Route to CCARE Contact Preference service", "Synchronise email-contact preference"])
    routing.append(["R02", "preferredContactChannel = SMS or VOICE", "Route to CCARE Contact Preference service", "Synchronise mobile-contact preference"])
    routing.append(["R03", "marketingConsent = false", "Set marketing opt-out flag", "Ensure regulatory consent compliance"])
    routing.append(["R04", "customerId is missing", "Reject with validation response", "Prevent an uncorrelated preference update"])
    format_sheet(routing)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
