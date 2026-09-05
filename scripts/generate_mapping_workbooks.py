"""Generate multi-sheet legacy ESB mapping workbooks for the telecom demo."""
from copy import copy
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).parents[1]
OUTPUT_DIR = ROOT / "data" / "legacy_artifacts" / "mapping_sheets"
HEADERS = [
    "Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)",
    "Target Mandatory(Y/N)",
]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]


def rows(*items):
    return [list(item) for item in items]


INT_01 = {
    "CCARE-ESB Request": rows(
        ("CCARE.customerId", "ESB.customerId", "Direct copy; trim whitespace.", "Y", "Y"),
        ("CCARE.msisdn", "ESB.msisdn", "Direct copy; validate E.164 MSISDN format.", "Y", "Y"),
        ("CCARE.billingAccountId", "ESB.billingAccountId", "Direct copy; reject when account is inactive.", "Y", "Y"),
        ("CCARE.customerType", "ESB.customerType", "Direct copy; map PREPAID/POSTPAID to canonical values.", "Y", "Y"),
        ("CCARE.customerCategory", "ESB.customerCategory", "If VIP, set PREMIUM; otherwise copy category.", "Y", "Y"),
        ("CCARE.customerStatus", "ESB.customerStatus", "Map ACTIVE/SUSPENDED/DISCONNECTED to canonical status.", "Y", "Y"),
        ("CCARE.firstName", "ESB.firstName", "Direct copy; title-case value.", "Y", "Y"),
        ("CCARE.lastName", "ESB.lastName", "Direct copy; title-case value.", "Y", "Y"),
        ("CCARE.emailAddress", "ESB.emailAddress", "Direct copy when syntactically valid; otherwise omit.", "N", "N"),
        ("CCARE.preferredLanguage", "ESB.preferredLanguage", "Map application language code to ISO-639-1 code.", "N", "N"),
        ("CCARE.kycStatus", "ESB.kycStatus", "Map VERIFIED to PASS; all other values to REVIEW.", "Y", "Y"),
        ("CCARE.servicePlanCode", "ESB.servicePlanCode", "Direct copy after legacy-plan to canonical-plan lookup.", "Y", "Y"),
        ("CCARE.billingCycleDay", "ESB.billingCycleDay", "Convert to integer from 1 through 28.", "Y", "Y"),
        ("CCARE.creditClass", "ESB.creditClass", "Map legacy credit class to billing credit band.", "N", "N"),
        ("CCARE.activationDate", "ESB.activationDate", "Convert DD-MON-YYYY to ISO-8601 date.", "N", "N"),
        ("CCARE.customerAddress", "ESB.customerAddress", "Normalize line breaks and trim to 255 characters.", "N", "N"),
    ),
    "ESB-BILLING Request": rows(
        ("ESB.customerId", "BILLING.customerId", "Direct copy.", "Y", "Y"),
        ("ESB.msisdn", "BILLING.msisdn", "Direct copy after E.164 validation.", "Y", "Y"),
        ("ESB.billingAccountId", "BILLING.billingAccountId", "Direct copy; use as billing account key.", "Y", "Y"),
        ("ESB.customerType", "BILLING.accountType", "Map canonical customer type to Billing account type.", "Y", "Y"),
        ("ESB.customerCategory", "BILLING.billingSegment", "If PREMIUM, set PREMIUM_POSTPAID; otherwise STANDARD_POSTPAID.", "Y", "Y"),
        ("ESB.customerStatus", "BILLING.accountStatus", "Map ACTIVE to OPEN; SUSPENDED to BARRED; DISCONNECTED to CLOSED.", "Y", "Y"),
        ("ESB.firstName", "BILLING.firstName", "Direct copy.", "Y", "Y"),
        ("ESB.lastName", "BILLING.lastName", "Direct copy.", "Y", "Y"),
        ("ESB.emailAddress", "BILLING.emailAddress", "Direct copy when populated.", "N", "N"),
        ("ESB.preferredLanguage", "BILLING.languageCode", "Direct copy of ISO-639-1 language code.", "N", "N"),
        ("ESB.kycStatus", "BILLING.kycVerificationStatus", "Map PASS to VERIFIED; REVIEW to PENDING.", "Y", "Y"),
        ("ESB.servicePlanCode", "BILLING.productOfferCode", "Lookup canonical plan in Billing product catalogue.", "Y", "Y"),
        ("ESB.billingCycleDay", "BILLING.billingCycleDay", "Direct integer copy.", "Y", "Y"),
        ("ESB.creditClass", "BILLING.creditClass", "Direct copy when available.", "N", "N"),
        ("ESB.activationDate", "BILLING.activationDate", "Direct ISO-8601 date copy.", "N", "N"),
        ("ESB.customerAddress", "BILLING.billingAddress", "Direct copy after address normalization.", "N", "N"),
    ),
    "BILLING-ESB Response": rows(
        ("BILLING.billingAccountId", "ESB.billingAccountId", "Direct copy; correlate to original request.", "Y", "Y"),
        ("BILLING.accountStatus", "ESB.billingAccountStatus", "Map OPEN/BARRED/CLOSED to response status.", "Y", "Y"),
        ("BILLING.billingSegment", "ESB.billingSegment", "Direct copy of assigned segment.", "Y", "Y"),
        ("BILLING.creditClass", "ESB.creditClass", "Direct copy when available.", "N", "N"),
        ("BILLING.creditLimit", "ESB.creditLimit", "Convert decimal amount to two decimal places.", "N", "N"),
        ("BILLING.billingCycleDay", "ESB.billingCycleDay", "Direct integer copy.", "Y", "Y"),
        ("BILLING.accountCreatedTimestamp", "ESB.accountCreatedTimestamp", "Convert to UTC ISO-8601 timestamp.", "Y", "Y"),
        ("BILLING.syncStatus", "ESB.syncStatus", "Direct copy of SUCCESS or FAILURE.", "Y", "Y"),
        ("BILLING.errorCode", "ESB.errorCode", "Copy only when syncStatus is FAILURE.", "N", "N"),
        ("BILLING.errorMessage", "ESB.errorMessage", "Copy only when syncStatus is FAILURE; truncate to 500 characters.", "N", "N"),
    ),
    "ESB-CCARE Response": rows(
        ("ESB.billingAccountId", "CCARE.billingAccountId", "Direct copy; correlate to customer profile.", "Y", "Y"),
        ("ESB.billingAccountStatus", "CCARE.billingAccountStatus", "Map response status to Customer Care display status.", "Y", "Y"),
        ("ESB.billingSegment", "CCARE.billingSegment", "Direct copy of assigned billing segment.", "Y", "Y"),
        ("ESB.creditClass", "CCARE.creditClass", "Direct copy when populated.", "N", "N"),
        ("ESB.creditLimit", "CCARE.creditLimit", "Direct copy of formatted decimal amount.", "N", "N"),
        ("ESB.billingCycleDay", "CCARE.billingCycleDay", "Direct integer copy.", "Y", "Y"),
        ("ESB.accountCreatedTimestamp", "CCARE.billingAccountCreatedAt", "Convert UTC timestamp to UI display timestamp.", "Y", "Y"),
        ("ESB.syncStatus", "CCARE.billingSyncStatus", "Direct copy for operational tracking.", "Y", "Y"),
        ("ESB.errorCode", "CCARE.billingSyncErrorCode", "Copy only for failed synchronisation.", "N", "N"),
        ("ESB.errorMessage", "CCARE.billingSyncErrorMessage", "Copy only for failed synchronisation.", "N", "N"),
    ),
}


INT_02 = {
    "CCARE-ESB Request": rows(
        ("CCARE.orderReference", "ESB.orderReference", "Direct copy; validate unique order reference.", "Y", "Y"),
        ("CCARE.customerId", "ESB.customerId", "Direct copy.", "Y", "Y"),
        ("CCARE.msisdn", "ESB.msisdn", "Validate E.164 then copy.", "Y", "Y"),
        ("CCARE.productOfferCode", "ESB.productOfferCode", "Map legacy offer code to canonical product offer.", "Y", "Y"),
        ("CCARE.serviceType", "ESB.serviceType", "Map MOBILE/FTTH to canonical service type.", "Y", "Y"),
        ("CCARE.salesAgentId", "ESB.salesAgentId", "Direct copy when assisted-sales order.", "N", "N"),
        ("CCARE.requestedActivationDate", "ESB.requestedActivationDate", "Convert to ISO-8601 date.", "N", "N"),
        ("CCARE.billingAccountId", "ESB.billingAccountId", "Direct copy.", "Y", "Y"),
        ("", "ESB.deviceImei", "Not applicable: Customer Care does not supply device IMEI.", "", "N"),
        ("", "ESB.simSerialNumber", "Not applicable: Customer Care does not supply SIM serial number.", "", "N"),
        ("", "ESB.portingFlag", "Not applicable: Customer Care order flow does not supply porting flag.", "", "N"),
        ("", "ESB.portingMsisdn", "Not applicable: Customer Care order flow does not supply porting MSISDN.", "", "N"),
    ),
    "CMOB-ESB Request": rows(
        ("CMOB.orderReference", "ESB.orderReference", "Direct copy; validate unique order reference.", "Y", "Y"),
        ("CMOB.customerId", "ESB.customerId", "Direct copy.", "Y", "Y"),
        ("CMOB.msisdn", "ESB.msisdn", "Validate E.164 then copy.", "Y", "Y"),
        ("CMOB.productOfferCode", "ESB.productOfferCode", "Map mobile-app offer code to canonical product offer.", "Y", "Y"),
        ("CMOB.deviceImei", "ESB.deviceImei", "Validate 15-digit IMEI; omit when SIM-only order.", "N", "N"),
        ("CMOB.simSerialNumber", "ESB.simSerialNumber", "Validate ICCID format; omit for eSIM-only request.", "N", "N"),
        ("CMOB.portingFlag", "ESB.portingFlag", "Direct Boolean copy.", "Y", "Y"),
        ("CMOB.portingMsisdn", "ESB.portingMsisdn", "Mandatory only when portingFlag is true.", "N", "N"),
        ("", "ESB.serviceType", "Not applicable: Mobile App does not supply service type in this legacy request.", "", "N"),
        ("", "ESB.salesAgentId", "Not applicable: Mobile App is a self-service channel.", "", "N"),
        ("", "ESB.requestedActivationDate", "Not applicable: Mobile App does not supply requested activation date.", "", "N"),
        ("", "ESB.billingAccountId", "Not applicable: Billing account is resolved by downstream services for this flow.", "", "N"),
    ),
    "ESB-ORDERMGMT Request": rows(
        ("ESB.orderReference", "ORDERMGMT.orderReference", "Direct copy; use as fulfilment correlation key.", "Y", "Y"),
        ("ESB.customerId", "ORDERMGMT.customerId", "Direct copy.", "Y", "Y"),
        ("ESB.msisdn", "ORDERMGMT.msisdn", "Direct copy.", "Y", "Y"),
        ("ESB.productOfferCode", "ORDERMGMT.productOfferCode", "Lookup canonical offer in fulfilment catalogue.", "Y", "Y"),
        ("ESB.serviceType", "ORDERMGMT.serviceType", "Direct canonical service type copy.", "Y", "Y"),
        ("ESB.salesAgentId", "ORDERMGMT.salesAgentId", "Direct copy when present.", "N", "N"),
        ("ESB.requestedActivationDate", "ORDERMGMT.requestedActivationDate", "Direct ISO-8601 date copy.", "N", "N"),
        ("ESB.billingAccountId", "ORDERMGMT.billingAccountId", "Direct copy.", "Y", "Y"),
        ("ESB.deviceImei", "ORDERMGMT.deviceImei", "Direct copy when device supplied.", "N", "N"),
        ("ESB.simSerialNumber", "ORDERMGMT.simSerialNumber", "Direct copy when physical SIM supplied.", "N", "N"),
        ("ESB.portingFlag", "ORDERMGMT.portingFlag", "Direct Boolean copy.", "Y", "Y"),
        ("ESB.portingMsisdn", "ORDERMGMT.portingMsisdn", "Copy only when porting is requested.", "N", "N"),
    ),
    "ESB-BILLING Request": rows(
        ("ESB.orderReference", "BILLING.orderReference", "Direct copy; use as billing provisioning correlation key.", "Y", "Y"),
        ("ESB.customerId", "BILLING.customerId", "Direct copy.", "Y", "Y"),
        ("ESB.msisdn", "BILLING.msisdn", "Direct copy.", "Y", "Y"),
        ("ESB.productOfferCode", "BILLING.productOfferCode", "Lookup canonical offer in Billing catalogue.", "Y", "Y"),
        ("ESB.serviceType", "BILLING.serviceType", "Direct copy.", "Y", "Y"),
        ("ESB.billingAccountId", "BILLING.billingAccountId", "Direct copy.", "Y", "Y"),
        ("ESB.requestedActivationDate", "BILLING.requestedActivationDate", "Direct ISO-8601 date copy.", "N", "N"),
        ("ESB.portingFlag", "BILLING.portingFlag", "Direct Boolean copy.", "Y", "Y"),
    ),
    "ORDERMGMT-ESB Response": rows(
        ("ORDERMGMT.orderReference", "ESB.orderReference", "Direct copy; correlate to original order.", "Y", "Y"),
        ("ORDERMGMT.orderStatus", "ESB.orderStatus", "Map fulfilment status to canonical status.", "Y", "Y"),
        ("ORDERMGMT.fulfilmentStatus", "ESB.fulfilmentStatus", "Direct copy.", "Y", "Y"),
        ("ORDERMGMT.scheduledActivationDate", "ESB.scheduledActivationDate", "Convert to ISO-8601 date.", "N", "N"),
        ("ORDERMGMT.simSerialNumber", "ESB.allocatedSimSerialNumber", "Copy allocated SIM when available.", "N", "N"),
        ("ORDERMGMT.errorCode", "ESB.orderErrorCode", "Copy only for rejected or failed order.", "N", "N"),
        ("ORDERMGMT.errorMessage", "ESB.orderErrorMessage", "Copy only for rejected or failed order.", "N", "N"),
    ),
    "BILLING-ESB Response": rows(
        ("BILLING.orderReference", "ESB.orderReference", "Direct copy; correlate to original order.", "Y", "Y"),
        ("BILLING.provisioningStatus", "ESB.billingProvisioningStatus", "Map Billing provisioning status to canonical status.", "Y", "Y"),
        ("BILLING.billingAccountId", "ESB.billingAccountId", "Direct copy.", "Y", "Y"),
        ("BILLING.errorCode", "ESB.billingErrorCode", "Copy only for failed provisioning.", "N", "N"),
        ("BILLING.errorMessage", "ESB.billingErrorMessage", "Copy only for failed provisioning.", "N", "N"),
    ),
    "ESB-CCARE Response": rows(
        ("ESB.orderReference", "CCARE.orderReference", "Direct copy.", "Y", "Y"),
        ("ESB.orderStatus", "CCARE.orderStatus", "Map canonical status to Customer Care display status.", "Y", "Y"),
        ("ESB.fulfilmentStatus", "CCARE.fulfilmentStatus", "Direct copy.", "Y", "Y"),
        ("ESB.scheduledActivationDate", "CCARE.scheduledActivationDate", "Direct ISO-8601 date copy.", "N", "N"),
        ("ESB.billingProvisioningStatus", "CCARE.billingProvisioningStatus", "Direct copy.", "Y", "Y"),
        ("ESB.orderErrorCode", "CCARE.orderErrorCode", "Copy only for failed order.", "N", "N"),
        ("ESB.orderErrorMessage", "CCARE.orderErrorMessage", "Copy only for failed order.", "N", "N"),
    ),
    "ESB-CMOB Response": rows(
        ("ESB.orderReference", "CMOB.orderReference", "Direct copy.", "Y", "Y"),
        ("ESB.orderStatus", "CMOB.orderStatus", "Map canonical status to mobile-app status label.", "Y", "Y"),
        ("ESB.fulfilmentStatus", "CMOB.fulfilmentStatus", "Direct copy.", "Y", "Y"),
        ("ESB.scheduledActivationDate", "CMOB.scheduledActivationDate", "Direct ISO-8601 date copy.", "N", "N"),
        ("ESB.billingProvisioningStatus", "CMOB.billingProvisioningStatus", "Direct copy.", "Y", "Y"),
        ("ESB.orderErrorCode", "CMOB.orderErrorCode", "Copy only for failed order.", "N", "N"),
        ("ESB.orderErrorMessage", "CMOB.orderErrorMessage", "Copy only for failed order.", "N", "N"),
    ),
    "Routing Rules": [
        ["RR-01", "Message originates from CCARE and CCARE.orderReference is populated.", "Accept the CCARE-ESB request and set the internal source channel to CCARE.", "Distinguishes assisted-sales orders from self-service orders."],
        ["RR-02", "Message originates from CMOB and CMOB.orderReference is populated.", "Accept the CMOB-ESB request and set the internal source channel to CMOB.", "Distinguishes self-service mobile orders from assisted-sales orders."],
        ["RR-03", "Both CCARE.orderReference and CMOB.orderReference are populated, or neither is populated.", "Reject the message and return a validation error to the originating channel.", "Prevents ambiguous or incomplete source routing."],
        ["RR-04", "ESB.deviceImei is populated, indicating a handset-bundle order.", "Fan out the order to ORDERMGMT for device fulfilment and to BILLING for bundle activation.", "Routes only hardware-bundle orders to both downstream systems; SIM-only orders do not meet this condition."],
        ["RR-05", "ESB.portingFlag is true.", "Route to the Order Management porting workflow; include ESB.portingMsisdn.", "Ensures mobile-number-porting orders use the specialist fulfilment path."],
        ["RR-06", "ORDERMGMT.fulfilmentStatus is FAILED or ORDERMGMT.orderStatus is REJECTED.", "Publish the failure response only to the originating channel identified by the internal source channel.", "Avoids sending an order failure to the wrong front-end application."],
        ["RR-07", "BILLING.provisioningStatus is FAILED.", "Publish the billing failure response only to the originating channel; retain the Order Management response for correlation.", "Provides channel-specific error handling while preserving the complete ESB audit trail."],
        ["RR-08", "ORDERMGMT.fulfilmentStatus is COMPLETE and BILLING.provisioningStatus is COMPLETE.", "Publish a consolidated SUCCESS response to the originating channel.", "Completes the end-to-end telecom order lifecycle."],
    ],
}


def build_workbook(filename: str, sheets: dict[str, list[list[str]]]) -> None:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, data in sheets.items():
        sheet = workbook.create_sheet(title=title)
        headers = ROUTING_HEADERS if title == "Routing Rules" else HEADERS
        sheet.append(headers)
        for row in data:
            sheet.append(row)
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F4E78")
        widths = (22, 58, 72, 62) if title == "Routing Rules" else (30, 32, 72, 24, 24)
        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        for row in sheet.iter_rows(min_row=2):
            alignment = copy(row[2].alignment)
            alignment.wrap_text = True
            alignment.vertical = "top"
            row[2].alignment = alignment
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    workbook.save(OUTPUT_DIR / filename)


if __name__ == "__main__":
    build_workbook("INT_01_Legacy_ESB_Mapping_Sheets.xlsx", INT_01)
    build_workbook("INT_02_Legacy_ESB_Mapping_Sheets.xlsx", INT_02)
