"""Create INT_16--INT_19 workbooks with distinct source, ESB, and target names."""
import json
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
        "id": "INT_16", "source": "CRM", "target": "APIM",
        "request": [
            ("customerEventId", "messageReference", "eventReference", "Direct copy", "Y", "Y"),
            ("crmCustomerId", "partyIdentifier", "subjectIdentifier", "Direct copy", "Y", "Y"),
            ("profileChangeType", "eventCategory", "notificationType", "Map CRM event type to governed event category", "Y", "Y"),
            ("changeOccurredAt", "eventOccurredAtUtc", "occurredAt", "Convert CRM local timestamp to ISO-8601 UTC", "Y", "Y"),
            ("profileRevision", "recordRevision", "versionNumber", "Direct copy", "Y", "Y"),
            ("primaryEmail", "contactEmail", "emailAddress", "Only when primaryEmail is present; normalize lowercase", "N", "N"),
            ("primaryMobile", "contactMsisdn", "phoneNumber", "Only when primaryMobile is present; format E.164", "N", "N"),
            ("marketingConsent", "privacyPreference", "consentState", "Map consent flag to governed privacy preference", "Y", "Y"),
            ("originatingChannel", "sourceChannel", "publisherChannel", "Direct copy", "Y", "Y"),
        ],
        "response": [
            ("publicationReceiptId", "acknowledgementReference", "eventReceiptId", "Direct copy", "Y", "Y"),
            ("publicationStatus", "deliveryOutcome", "eventDeliveryStatus", "Map API publication status to CRM delivery status", "Y", "Y"),
            ("publishedAt", "acknowledgedAtUtc", "receiptTimestamp", "Convert API timestamp to CRM UTC receipt timestamp", "Y", "Y"),
            ("rejectionReason", "errorDescription", "publicationErrorText", "Only when publication is rejected; format error description", "N", "N"),
        ],
        "routing": [("R01", "marketingConsent = false", "Publish a restricted profile event", "Prevent marketing attributes from being exposed")],
    },
    {
        "id": "INT_17", "source": "CCARE", "target": "PROVISIONING",
        "request": [
            ("suspensionRequestId", "serviceChangeReference", "requestReference", "Direct copy", "Y", "Y"),
            ("customerAccountNumber", "partyIdentifier", "subscriberIdentifier", "Direct copy", "Y", "Y"),
            ("customerServiceId", "serviceReference", "networkServiceIdentifier", "Direct copy", "Y", "Y"),
            ("suspensionReasonCode", "changeReason", "suspendReason", "Map care reason code to provisioning suspension reason", "Y", "Y"),
            ("requestedSuspensionAt", "effectiveAtUtc", "suspensionStartTime", "Convert requested date-time to ISO-8601 UTC", "Y", "Y"),
            ("requestedResumeAt", "resumeAtUtc", "suspensionEndTime", "Only when resume date is supplied; convert to ISO-8601 UTC", "N", "N"),
            ("casePriority", "processingPriority", "workPriority", "if casePriority is URGENT, set HIGH; otherwise copy casePriority.", "Y", "Y"),
            ("agentIdentifier", "requestedBy", "careAgentId", "Direct copy", "Y", "Y"),
            ("caseNotes", "changeNarrative", "operatorNotes", "Only when caseNotes is present; trim and format text", "N", "N"),
        ],
        "response": [
            ("provisioningJobId", "fulfilmentReference", "suspensionJobId", "Direct copy", "Y", "Y"),
            ("jobStatus", "fulfilmentOutcome", "suspensionStatus", "Map provisioning status to Customer Care suspension status", "Y", "Y"),
            ("completedAt", "completedAtUtc", "processedTimestamp", "Convert completion time to CRM-compatible UTC timestamp", "Y", "Y"),
            ("failureDetail", "errorDescription", "suspensionFailureText", "Only when the job fails; normalize error detail", "N", "N"),
        ],
        "routing": [("R01", "casePriority = URGENT", "Route to priority provisioning queue", "Expedite critical service suspensions")],
    },
    {
        "id": "INT_18", "source": "PARTNERPORTAL", "target": "CUSTOMER360",
        "request": [
            ("partnerLocationUpdateId", "locationChangeReference", "locationUpdateReference", "Direct copy", "Y", "Y"),
            ("partnerCustomerReference", "externalPartyReference", "masterCustomerIdentifier", "Direct copy", "Y", "Y"),
            ("partnerSiteCode", "serviceLocationReference", "locationIdentifier", "Direct copy", "Y", "Y"),
            ("streetAddress", "postalAddressLine", "addressLine1", "Format address line breaks and trim spaces", "Y", "Y"),
            ("townName", "localityName", "cityName", "Normalize city text", "Y", "Y"),
            ("partnerPostcode", "postalAreaCode", "postalCode", "Format postal code to canonical representation", "Y", "Y"),
            ("regionName", "administrativeRegion", "stateOrProvince", "Map partner region to governed administrative region", "Y", "Y"),
            ("countryIsoCode", "countryCode", "countryCode", "Normalize ISO country code uppercase", "Y", "Y"),
            ("locationCategory", "addressUsageType", "locationType", "Map partner location category to Customer 360 location type", "Y", "Y"),
            ("validFrom", "effectiveFromUtc", "validFromTimestamp", "Convert validity timestamp to ISO-8601 UTC", "Y", "Y"),
            ("partnerContactName", "siteContactName", "contactPerson", "Only when partnerContactName is present; normalize spacing", "N", "N"),
            ("partnerContactPhone", "siteContactMsisdn", "contactTelephone", "Only when partnerContactPhone is present; format E.164", "N", "N"),
        ],
        "response": [
            ("masterLocationId", "goldenLocationReference", "customer360LocationId", "Direct copy", "Y", "Y"),
            ("mergeStatus", "consolidationOutcome", "partnerUpdateStatus", "Map consolidation status to partner-facing update status", "Y", "Y"),
            ("processedTimestamp", "acknowledgedAtUtc", "partnerAcknowledgedAt", "Convert processing timestamp to ISO-8601 UTC", "Y", "Y"),
            ("validationIssue", "errorDescription", "locationValidationMessage", "Only when validation fails; format validation issue", "N", "N"),
        ],
        "routing": [("R01", "locationCategory = SERVICE", "Apply service-location validation", "Validate network-serviceable addresses")],
    },
    {
        "id": "INT_19", "source": "ORDERMGMT", "target": "DIGITALSALES",
        "request": [
            ("fulfilmentUpdateId", "orderEventReference", "orderUpdateIdentifier", "Direct copy", "Y", "Y"),
            ("orderManagementId", "orderReference", "digitalOrderReference", "Direct copy", "Y", "Y"),
            ("orderCustomerId", "partyIdentifier", "customerIdentifier", "Direct copy", "Y", "Y"),
            ("fulfilmentState", "deliveryOutcome", "orderStatus", "Map fulfilment state to Digital Sales order status", "Y", "Y"),
            ("dispatchDateTime", "dispatchedAtUtc", "dispatchTimestamp", "Convert dispatch date-time to ISO-8601 UTC", "Y", "Y"),
            ("estimatedDeliveryDate", "deliveryDueAtUtc", "expectedDeliveryTimestamp", "Convert estimated date to ISO-8601 delivery timestamp", "Y", "Y"),
            ("carrierTrackingCode", "consignmentReference", "trackingNumber", "Direct copy", "N", "N"),
            ("deliveryPartnerCode", "carrierCode", "carrierIdentifier", "Map delivery partner code to carrier identifier", "N", "N"),
            ("deliveryAttemptCount", "deliveryAttemptTotal", "attemptCount", "Direct copy", "Y", "Y"),
            ("exceptionReasonCode", "deliveryExceptionCode", "exceptionCode", "Only when fulfilmentState is EXCEPTION; normalize reason code", "N", "N"),
            ("customerMessage", "deliveryNarrative", "statusMessage", "Only when customerMessage is present; format for digital display", "N", "N"),
        ],
        "response": [
            ("digitalReceiptId", "acknowledgementReference", "fulfilmentReceiptId", "Direct copy", "Y", "Y"),
            ("displayStatus", "customerNotificationOutcome", "acknowledgementStatus", "Map displayed order status to fulfilment acknowledgement", "Y", "Y"),
            ("displayedAt", "acknowledgedAtUtc", "acknowledgementTimestamp", "Convert display timestamp to ISO-8601 UTC", "Y", "Y"),
            ("displayFailureMessage", "errorDescription", "notificationFailureText", "Only when display delivery fails; normalize message", "N", "N"),
        ],
        "routing": [("R01", "fulfilmentState = EXCEPTION", "Publish delivery-exception update", "Notify the customer about an exceptional fulfilment outcome")],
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
    for index, width in enumerate([32, 32, 64, 23, 23], start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def add_sheet(workbook, title, source_system, target_system, mappings):
    sheet = workbook.create_sheet(title)
    sheet.append(HEADERS)
    for source, target, rule, source_required, target_required in mappings:
        sheet.append([f"{source_system}.{source}", f"{target_system}.{target}", rule, source_required, target_required])
    format_sheet(sheet)


def create_workbook(scenario):
    workbook = Workbook()
    workbook.remove(workbook.active)
    request_source_to_esb = [(source, esb, rule, source_required, target_required) for source, esb, _, rule, source_required, target_required in scenario["request"]]
    request_esb_to_target = [(esb, target, "Direct copy", source_required, target_required) for _, esb, target, _, source_required, target_required in scenario["request"]]
    response_target_to_esb = [(source, esb, rule, source_required, target_required) for source, esb, _, rule, source_required, target_required in scenario["response"]]
    response_esb_to_source = [(esb, target, "Direct copy", source_required, target_required) for _, esb, target, _, source_required, target_required in scenario["response"]]
    add_sheet(workbook, f"{scenario['source']}-ESB Request", scenario["source"], "ESB", request_source_to_esb)
    add_sheet(workbook, f"ESB-{scenario['target']} Request", "ESB", scenario["target"], request_esb_to_target)
    add_sheet(workbook, f"{scenario['target']}-ESB Response", scenario["target"], "ESB", response_target_to_esb)
    add_sheet(workbook, f"ESB-{scenario['source']} Response", "ESB", scenario["source"], response_esb_to_source)
    routing = workbook.create_sheet("Routing Rules")
    routing.append(ROUTING_HEADERS)
    for rule in scenario["routing"]:
        routing.append(rule)
    format_sheet(routing)
    output = OUTPUT_DIR / f"{scenario['id']}_Legacy_ESB_Mapping_Sheets.xlsx"
    workbook.save(output)
    return output


def create_request_trace(scenario):
    """Keep controlled payload-trace fixtures aligned with the revised fields."""
    source_data = {source: f"{scenario['id']}-SOURCE-{index:02d}" for index, (source, *_rest) in enumerate(scenario["request"], start=1)}
    esb_data = {esb: f"{scenario['id']}-ESB-{index:02d}" for index, (_source, esb, *_rest) in enumerate(scenario["request"], start=1)}
    target_data = {target: f"{scenario['id']}-TARGET-{index:02d}" for index, (_source, _esb, target, *_rest) in enumerate(scenario["request"], start=1)}
    trace = {
        "interface_id": scenario["id"],
        "correlation_id": f"{scenario['id']}-TEST-001",
        "direction": "request",
        "payloads": [
            {"stage": "source", "system_id": scenario["source"], "timestamp": "2026-10-30T10:00:00Z", "data": source_data},
            {"stage": "esb_output", "system_id": "ESB", "timestamp": "2026-10-30T10:00:01Z", "data": esb_data},
            {"stage": "target", "system_id": scenario["target"], "timestamp": "2026-10-30T10:00:02Z", "data": target_data},
        ],
    }
    output = ROOT / "data" / "seed" / f"{scenario['id'].lower()}_payload_trace.json"
    output.write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
    return output


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for scenario in SCENARIOS:
        print(create_workbook(scenario))
        print(create_request_trace(scenario))


if __name__ == "__main__":
    main()
