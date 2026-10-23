"""Create the transformation-rich one-source-to-one-target workbook for INT_09."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


HEADERS = ["Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)", "Target Mandatory(Y/N)"]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]
OUTPUT = Path(__file__).parents[1] / "data" / "legacy_artifacts" / "mapping_sheets" / "INT_09_Legacy_ESB_Mapping_Sheets.xlsx"

REQUEST_MAPPINGS = [
    ("digitalOrderId", "orderReference", "Direct copy", "Y", "Y"),
    ("customerId", "customerId", "Direct copy", "Y", "Y"),
    ("orderTimestamp", "requestedAt", "Convert local timestamp to ISO-8601 UTC", "Y", "Y"),
    ("orderAmountPaise", "orderAmount", "Convert paise to decimal currency amount", "Y", "Y"),
    ("customerTier", "priorityTier", "if GOLD, set PRIORITY; otherwise copy customerTier.", "Y", "Y"),
    ("promoCode", "promotionCode", "Only when promoCode is present; normalise uppercase", "N", "N"),
    ("deliveryAddress", "deliveryAddress", "Format and trim address line breaks", "Y", "Y"),
    ("paymentMethod", "paymentMethod", "Map CARD/WALLET to Order Management payment code", "Y", "Y"),
    ("paymentToken", "paymentToken", "Only when paymentMethod is CARD", "N", "N"),
    ("requestedBy", "requestedBy", "Direct copy", "Y", "Y"),
]

RESPONSE_MAPPINGS = [
    ("orderReference", "digitalOrderId", "Direct copy", "Y", "Y"),
    ("orderId", "orderId", "Direct copy", "Y", "Y"),
    ("orderStatus", "orderStatus", "Map Order Management status to digital-sales status", "Y", "Y"),
    ("validationCode", "validationCode", "Direct copy when supplied", "N", "N"),
    ("validationMessage", "validationMessage", "Direct copy when supplied", "N", "N"),
    ("acceptedTimestamp", "acceptedTimestamp", "Convert to ISO-8601 UTC timestamp", "Y", "Y"),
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
    for index, width in enumerate([31, 31, 57, 23, 23], start=1):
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
    add_mapping_sheet(workbook, "DIGITALSALES-ESB Request", "DIGITALSALES", "ESB", REQUEST_MAPPINGS)
    add_mapping_sheet(workbook, "ESB-ORDERMGMT Request", "ESB", "ORDERMGMT", REQUEST_MAPPINGS)
    add_mapping_sheet(workbook, "ORDERMGMT-ESB Response", "ORDERMGMT", "ESB", RESPONSE_MAPPINGS)
    add_mapping_sheet(workbook, "ESB-DIGITALSALES Response", "ESB", "DIGITALSALES", RESPONSE_MAPPINGS)

    routing = workbook.create_sheet("Routing Rules")
    routing.append(ROUTING_HEADERS)
    routing.append(["R01", "paymentMethod = CARD", "Route to card-payment validation", "Validate a tokenised card payment before order creation"])
    routing.append(["R02", "customerTier = GOLD", "Apply PRIORITY order handling", "Prioritise premium digital-sales customers"])
    routing.append(["R03", "promoCode is present", "Route to promotion validation", "Validate campaign eligibility before accepting the order"])
    routing.append(["R04", "orderAmountPaise <= 0", "Reject with validation response", "Prevent a zero or negative-value order"])
    format_sheet(routing)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
