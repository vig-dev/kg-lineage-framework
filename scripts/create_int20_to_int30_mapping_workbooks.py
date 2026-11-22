"""Create varied ESB mapping-workbook fixtures for INT_20 through INT_30.

These scenarios intentionally differ in topology, message direction, payload
width, optionality, and documented transformation style for scale evaluation.
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).parents[1]
OUTPUT_DIR = ROOT / "data" / "legacy_artifacts" / "mapping_sheets"
HEADERS = ["Source", "Target", "Transformation Rule", "Source Mandatory (Y/N)", "Target Mandatory(Y/N)"]
ROUTING_HEADERS = ["Rule ID", "Condition", "Routing Action", "Business Purpose"]


SCENARIOS = [
    {
        "id": "INT_20", "sources": ["CRM", "CMOB", "PARTNERPORTAL"], "targets": ["CUSTOMER360"],
        "fields": ["customerId", "profileVersion", "firstName", "lastName", "emailAddress", "mobileNumber", "contactPreference", "addressLine1", "postalCode", "customerTier", "updatedTimestamp"],
        "routing": [("R01", "profileVersion is newer", "Merge into golden record", "Avoid overwriting a newer customer profile")],
        "response": True,
    },
    {
        "id": "INT_21", "sources": ["ORDERMGMT"], "targets": ["BILLING", "CRM", "NOTIFICATION"],
        "fields": ["orderId", "customerId", "orderStatus", "fulfilmentStatus", "dispatchTimestamp", "deliveryDate", "trackingNumber", "productOfferCode", "quantity", "amountMinor", "currencyCode", "priorityCode"],
        "routing": [("R01", "orderStatus = COMPLETED", "Fan out fulfilment event", "Synchronise order completion to all consumers")],
        "response": True,
    },
    {
        "id": "INT_22", "sources": ["DIGITALSALES"], "targets": ["PAYMENTS"],
        "fields": ["paymentRequestId", "customerId", "amountMinor", "currencyCode", "paymentMethod", "paymentToken"],
        "routing": [("R01", "paymentMethod = CARD", "Route for card authorisation", "Authorise a tokenised card transaction")],
        "response": True,
    },
    {
        "id": "INT_23", "sources": ["CMOB"], "targets": ["IDENTITY"],
        "fields": ["verificationRequestId", "customerId", "fullName", "dateOfBirth", "documentType", "documentNumber", "documentExpiryDate", "countryCode", "mobileNumber", "emailAddress", "consentFlag", "submittedTimestamp"],
        "routing": [("R01", "documentType = PASSPORT", "Use passport verification profile", "Apply the correct identity-provider validation")],
        "response": True,
    },
    {
        "id": "INT_24", "sources": ["PROVISIONING"], "targets": ["NETWORKINVENTORY", "ANALYTICS"],
        "fields": ["activationEventId", "serviceId", "customerId", "networkElementId", "simSerialNumber", "imei", "imsi", "msisdn", "productOfferCode", "serviceStatus", "activationTimestamp", "planCode", "networkType", "regionCode", "cellId", "bandwidthMbps", "ipAddress", "configurationVersion", "technicianId", "completionCode", "failureReason", "eventTimestamp"],
        "routing": [("R01", "serviceStatus = ACTIVE", "Publish inventory and analytics updates", "Synchronise completed service activation")],
        "response": True,
    },
    {
        "id": "INT_25", "sources": ["BILLING"], "targets": ["NOTIFICATION"],
        "fields": ["invoiceId", "customerId", "invoiceNumber", "invoiceAmountMinor", "currencyCode", "dueDate", "deliveryChannel"],
        "routing": [("R01", "deliveryChannel = EMAIL", "Send invoice email", "Deliver an electronic invoice notification")],
        "response": False,
    },
    {
        "id": "INT_26", "sources": ["DIGITALSALES"], "targets": ["FRAUD"],
        "fields": ["refundRequestId", "originalOrderId", "customerId", "accountId", "refundAmountMinor", "currencyCode", "paymentMethod", "paymentToken", "deviceId", "ipAddress", "emailAddress", "mobileNumber", "refundReasonCode", "requestedTimestamp", "customerTier", "previousRefundCount", "merchantId", "channelCode"],
        "routing": [("R01", "refundAmountMinor > 500000", "Route to enhanced fraud screening", "Apply heightened review to a high-value refund")],
        "response": True,
    },
    {
        "id": "INT_27", "sources": ["ORDERMGMT"], "targets": ["REWARDS"],
        "fields": ["accrualEventId", "orderId", "customerId", "loyaltyAccountId", "productOfferCode", "quantity", "amountMinor", "currencyCode", "orderTimestamp", "customerTier"],
        "routing": [("R01", "customerTier = GOLD", "Apply tier bonus", "Award the premium loyalty-points multiplier")],
        "response": True,
    },
    {
        "id": "INT_28", "sources": ["PARTNERPORTAL"], "targets": ["DOCUMENTS"],
        "fields": ["documentSubmissionId", "customerId", "caseId", "documentType", "documentName", "documentFormat", "documentSizeBytes", "documentChecksum", "documentContentReference", "issuerName", "issuerCountry", "issuedDate", "expiryDate", "verificationStatus", "submittedBy", "submittedTimestamp", "consentFlag", "retentionCategory", "classificationCode", "languageCode", "pageCount", "isEncrypted", "encryptionAlgorithm", "sourceChannel", "partnerId", "reviewRequired", "reviewReason", "notes"],
        "routing": [("R01", "reviewRequired = true", "Route to manual document review", "Ensure exceptional documents receive a compliance review")],
        "response": True,
    },
    {
        "id": "INT_29", "sources": ["CATALOG"], "targets": ["DIGITALSALES", "ORDERMGMT", "CMOB"],
        "fields": ["catalogueEventId", "productOfferCode", "productName", "productDescription", "productCategory", "brandName", "offerStatus", "validFromDate", "validToDate", "recurringAmountMinor", "oneTimeAmountMinor", "currencyCode", "taxCode", "contractTermMonths", "dataAllowanceGb", "voiceAllowanceMinutes", "smsAllowance", "networkType", "roamingEligible", "deviceRequired", "compatibleDeviceType", "promotionCode", "priorityCode", "updatedTimestamp", "versionNumber"],
        "routing": [("R01", "offerStatus = ACTIVE", "Distribute catalogue update", "Publish an active offer to all consuming channels")],
        "response": False,
    },
    {
        "id": "INT_30", "sources": ["CMOB"], "targets": ["FSM", "NOTIFICATION"],
        "fields": ["faultTicketId", "customerId", "serviceId", "reportedTimestamp", "faultCategory", "faultDescription", "severityCode", "preferredAppointmentDate", "preferredTimeSlot", "serviceAddress", "postalCode", "contactNumber", "deviceImei", "networkType", "outageReference"],
        "routing": [("R01", "severityCode = CRITICAL", "Create urgent work order and notification", "Prioritise a critical customer fault")],
        "response": True,
    },
]


def format_sheet(sheet):
    fill = PatternFill("solid", fgColor="1F4E78")
    for cell in sheet[1]:
        cell.fill = fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    for index, width in enumerate([31, 31, 61, 23, 23], start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def canonical_name(field: str) -> str:
    replacements = {
        # Canonical ESB names deliberately differ from common application names.
        # This provides visible intermediary dependency nodes for lineage and
        # dependency-hotspot exploration.
        "customerId": "partyIdentifier", "serviceId": "serviceReference",
        "orderId": "orderReference", "accountId": "accountReference",
        "profileVersion": "recordVersion", "firstName": "givenName", "lastName": "familyName",
        "fullName": "legalName", "emailAddress": "contactEmail", "mobileNumber": "contactMsisdn",
        "contactNumber": "preferredContactNumber", "contactPreference": "contactPreferenceCode",
        "addressLine1": "postalAddressLine1", "serviceAddress": "serviceLocation",
        "postalCode": "postalAreaCode", "customerTier": "segmentationTier",
        "productOfferCode": "commercialOfferCode", "productName": "commercialOfferName",
        "productDescription": "commercialOfferDescription", "productCategory": "offerCategory",
        "brandName": "supplierBrand", "quantity": "requestedQuantity", "currencyCode": "settlementCurrency",
        "paymentMethod": "paymentInstrumentType", "paymentToken": "tokenReference",
        "documentType": "documentKind", "documentNumber": "documentReference",
        "documentName": "documentLabel", "documentFormat": "documentMediaType",
        "documentSizeBytes": "contentLengthBytes", "documentChecksum": "contentDigest",
        "documentContentReference": "contentLocator", "networkElementId": "networkAssetIdentifier",
        "simSerialNumber": "simIdentifier", "activationEventId": "activationReference",
        "faultTicketId": "incidentReference", "faultCategory": "incidentCategory",
        "faultDescription": "incidentDescription", "trackingNumber": "consignmentReference",
        "invoiceId": "billingDocumentIdentifier", "invoiceNumber": "billingDocumentNumber",
        "deliveryChannel": "notificationChannel", "loyaltyAccountId": "rewardsAccountReference",
        "refundRequestId": "refundReference", "originalOrderId": "originalOrderReference",
        "verificationRequestId": "verificationReference", "caseId": "caseReference",
        "amountMinor": "amount", "invoiceAmountMinor": "invoiceAmount", "refundAmountMinor": "refundAmount",
        "recurringAmountMinor": "recurringAmount", "oneTimeAmountMinor": "oneTimeAmount",
        "orderStatus": "status", "fulfilmentStatus": "status", "serviceStatus": "status",
        "priorityCode": "priority", "updatedTimestamp": "updatedAtUtc", "submittedTimestamp": "submittedAtUtc",
        "requestedTimestamp": "requestedAtUtc", "activationTimestamp": "activatedAtUtc", "eventTimestamp": "eventAtUtc",
        "reportedTimestamp": "reportedAtUtc", "orderTimestamp": "orderedAtUtc", "dispatchTimestamp": "dispatchedAtUtc",
    }
    return replacements.get(field, field)


def target_name(source_field: str, esb_field: str) -> str:
    """Use application-facing target names rather than reusing ESB canonical names."""
    target_replacements = {
        "customerId": "customerIdentifier", "serviceId": "serviceId", "orderId": "orderId",
        "accountId": "accountId", "profileVersion": "profileVersion", "firstName": "firstName",
        "lastName": "lastName", "fullName": "fullName", "emailAddress": "emailAddress",
        "mobileNumber": "mobileNumber", "contactNumber": "contactNumber",
        "contactPreference": "contactPreference", "addressLine1": "addressLine1",
        "serviceAddress": "serviceAddress", "postalCode": "postalCode", "customerTier": "customerTier",
        "productOfferCode": "productOfferCode", "productName": "productName",
        "productDescription": "productDescription", "productCategory": "productCategory",
        "brandName": "brandName", "quantity": "quantity", "currencyCode": "currencyCode",
        "paymentMethod": "paymentMethod", "paymentToken": "paymentToken",
        "documentType": "documentType", "documentNumber": "documentNumber",
        "documentName": "documentName", "documentFormat": "documentFormat",
        "documentSizeBytes": "documentSizeBytes", "documentChecksum": "documentChecksum",
        "documentContentReference": "documentContentReference", "networkElementId": "networkElementId",
        "simSerialNumber": "simSerialNumber", "activationEventId": "activationEventId",
        "faultTicketId": "faultTicketId", "faultCategory": "faultCategory",
        "faultDescription": "faultDescription", "trackingNumber": "trackingNumber",
        "invoiceId": "invoiceId", "invoiceNumber": "invoiceNumber",
        "deliveryChannel": "deliveryChannel", "loyaltyAccountId": "loyaltyAccountId",
        "refundRequestId": "refundRequestId", "originalOrderId": "originalOrderId",
        "verificationRequestId": "verificationRequestId", "caseId": "caseId",
    }
    if esb_field.endswith("AtUtc"):
        return "effectiveAt"
    return target_replacements.get(source_field, source_field)


def rule_for(field: str) -> str:
    lowered = field.lower()
    if "amountminor" in lowered:
        return "Convert minor currency units to decimal amount"
    if "timestamp" in lowered:
        return "Convert local timestamp to ISO-8601 UTC"
    if lowered.endswith("date"):
        return "Convert date to ISO-8601 calendar format"
    if lowered.endswith("code") or lowered.endswith("status") or lowered.endswith("type"):
        return "Map source code to canonical integration value"
    if any(token in lowered for token in ("tier", "severity", "reviewrequired", "encrypted", "roamingeligible")):
        return f"if {field} indicates elevated handling, set the corresponding canonical flag; otherwise copy the value."
    if any(token in lowered for token in ("note", "description", "email", "mobile", "contact", "address", "name", "phone")):
        return f"Only when {field} is present; normalize and trim the value"
    if any(token in lowered for token in ("checksum", "documentcontent", "token", "ipaddress")):
        return f"Format {field} for the canonical ESB representation"
    return "Direct copy"


def required(field: str) -> str:
    optional = ("note", "description", "reason", "reference", "promotion", "appointment", "device", "ipaddress", "comment")
    return "N" if any(token in field.lower() for token in optional) else "Y"


def request_rows(fields: list[str], source: str) -> list[tuple[str, str, str, str, str]]:
    return [(field, canonical_name(field), rule_for(field), required(field), required(field)) for field in fields]


def target_rows(fields: list[str]) -> list[tuple[str, str, str, str, str]]:
    rows = []
    for field in fields:
        canonical = canonical_name(field)
        target_field = target_name(field, canonical)
        rows.append((canonical, target_field, "Direct copy", required(field), required(field)))
    return rows


def response_rows() -> list[tuple[str, str, str, str, str]]:
    return [
        ("acknowledgementId", "acknowledgementId", "Direct copy", "Y", "Y"),
        ("processingStatus", "processingStatus", "Map target acknowledgement to canonical status", "Y", "Y"),
        ("correlationId", "correlationId", "Direct copy", "Y", "Y"),
        ("errorCode", "errorCode", "Only when an error is returned; normalize error code", "N", "N"),
    ]


def add_mapping_sheet(workbook, title: str, source_system: str, target_system: str, rows):
    sheet = workbook.create_sheet(title)
    sheet.append(HEADERS)
    for source, target, rule, source_required, target_required in rows:
        sheet.append([f"{source_system}.{source}", f"{target_system}.{target}", rule, source_required, target_required])
    format_sheet(sheet)


def create_workbook(scenario: dict):
    workbook = Workbook()
    workbook.remove(workbook.active)
    fields = scenario["fields"]
    for source in scenario["sources"]:
        add_mapping_sheet(workbook, f"{source}-ESB Request", source, "ESB", request_rows(fields, source))
    for target in scenario["targets"]:
        add_mapping_sheet(workbook, f"ESB-{target} Request", "ESB", target, target_rows(fields))
    if scenario["response"]:
        primary_target = scenario["targets"][0]
        primary_source = scenario["sources"][0]
        add_mapping_sheet(workbook, f"{primary_target}-ESB Response", primary_target, "ESB", response_rows())
        add_mapping_sheet(workbook, f"ESB-{primary_source} Response", "ESB", primary_source, response_rows())

    routing = workbook.create_sheet("Routing Rules")
    routing.append(ROUTING_HEADERS)
    for rule_id, condition, action, purpose in scenario["routing"]:
        routing.append([rule_id, condition, action, purpose])
    format_sheet(routing)

    output = OUTPUT_DIR / f"{scenario['id']}_Legacy_ESB_Mapping_Sheets.xlsx"
    workbook.save(output)
    return output


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for scenario in SCENARIOS:
        print(create_workbook(scenario))


if __name__ == "__main__":
    main()
