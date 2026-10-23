"""Create the one-source-to-three-target legacy mapping workbook for INT_08."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


HEADERS = ["Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)", "Target Mandatory(Y/N)"]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]
OUTPUT = Path(__file__).parents[1] / "data" / "legacy_artifacts" / "mapping_sheets" / "INT_08_Legacy_ESB_Mapping_Sheets.xlsx"

SOURCE_MAPPINGS = [
    ("serviceId", "serviceId", "Direct copy", "Y", "Y"),
    ("customerId", "customerId", "Direct copy", "Y", "Y"),
    ("activationReference", "activationReference", "Direct copy", "Y", "Y"),
    ("activationStatus", "activationStatus", "Map PROVISIONED to ACTIVE", "Y", "Y"),
    ("activationTimestamp", "activationTimestamp", "Convert to ISO-8601 UTC timestamp", "Y", "Y"),
    ("productOfferCode", "productOfferCode", "Direct copy", "Y", "Y"),
]

TARGET_MAPPINGS = {
    "BILLING": [
        ("serviceId", "serviceId", "Direct copy", "Y", "Y"),
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("activationStatus", "activationStatus", "Direct copy", "Y", "Y"),
        ("activationTimestamp", "billingStartTimestamp", "Direct copy", "Y", "Y"),
        ("productOfferCode", "productOfferCode", "Direct copy", "Y", "Y"),
    ],
    "CRM": [
        ("serviceId", "serviceId", "Direct copy", "Y", "Y"),
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("activationStatus", "serviceStatus", "Direct copy", "Y", "Y"),
        ("activationReference", "activationReference", "Direct copy", "Y", "Y"),
        ("productOfferCode", "productOfferCode", "Direct copy", "Y", "Y"),
    ],
    "CUSTOMER360": [
        ("serviceId", "serviceId", "Direct copy", "Y", "Y"),
        ("customerId", "customerId", "Direct copy", "Y", "Y"),
        ("activationStatus", "serviceStatus", "Direct copy", "Y", "Y"),
        ("activationTimestamp", "activationTimestamp", "Direct copy", "Y", "Y"),
        ("productOfferCode", "productOfferCode", "Direct copy", "Y", "Y"),
    ],
}

RESPONSE_MAPPINGS = [
    ("serviceId", "serviceId", "Direct copy", "Y", "Y"),
    ("activationReference", "activationReference", "Direct copy", "Y", "Y"),
    ("distributionStatus", "distributionStatus", "Map target acknowledgement to ESB status", "Y", "Y"),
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
    add_mapping_sheet(workbook, "PROVISIONING-ESB Request", "PROVISIONING", "ESB", SOURCE_MAPPINGS)
    for target_system, mappings in TARGET_MAPPINGS.items():
        add_mapping_sheet(workbook, f"ESB-{target_system} Request", "ESB", target_system, mappings)
    add_mapping_sheet(workbook, "BILLING-ESB Response", "BILLING", "ESB", RESPONSE_MAPPINGS)
    add_mapping_sheet(workbook, "ESB-PROVISIONING Response", "ESB", "PROVISIONING", RESPONSE_MAPPINGS)

    routing = workbook.create_sheet("Routing Rules")
    routing.append(ROUTING_HEADERS)
    routing.append(["R01", "activationStatus = ACTIVE", "Distribute activation to Billing, CRM and Customer 360", "Synchronise all downstream service views"])
    routing.append(["R02", "activationStatus = FAILED", "Route failure acknowledgement to Provisioning", "Avoid downstream activation after provisioning failure"])
    routing.append(["R03", "customerId is missing", "Reject the distribution request", "Prevent an uncorrelated service activation"])
    routing.append(["R04", "productOfferCode is missing", "Route to billing exception queue", "Ensure a billable offer is present"])
    format_sheet(routing)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
