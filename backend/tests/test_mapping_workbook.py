from io import BytesIO
from pathlib import Path

from app.legacy.mapping_workbook import parse_mapping_workbook


ARTIFACTS = Path(__file__).parents[2] / "data" / "legacy_artifacts" / "mapping_sheets"


def test_int_01_workbook_creates_metadata():
    content = BytesIO((ARTIFACTS / "INT_01_Legacy_ESB_Mapping_Sheets.xlsx").read_bytes())
    parsed = parse_mapping_workbook(content, "INT_01")
    assert len(parsed.mappings) == 52
    assert any(field.id == "BILLING.billingSegment" for field in parsed.fields)


def test_int_02_workbook_skips_blank_source_rows():
    content = BytesIO((ARTIFACTS / "INT_02_Legacy_ESB_Mapping_Sheets.xlsx").read_bytes())
    parsed = parse_mapping_workbook(content, "INT_02")
    assert len(parsed.mappings) == 62
    assert any(field.id == "ESB.deviceImei" for field in parsed.fields)
    assert any(mapping.target_mandatory is False for mapping in parsed.mappings)
    assert len(parsed.routing_rules) == 8
    assert {mapping.direction for mapping in parsed.mappings} == {"request", "response"}
    assert any(mapping.message_leg == "CCARE-ESB Request" for mapping in parsed.mappings)


def test_int_07_workbook_models_four_sources_converging_on_one_target():
    content = BytesIO((ARTIFACTS / "INT_07_Legacy_ESB_Mapping_Sheets.xlsx").read_bytes())
    parsed = parse_mapping_workbook(content, "INT_07")
    customer_id_sources = {
        mapping.source_field_id for mapping in parsed.mappings
        if mapping.target_field_id == "ESB.customerId" and mapping.direction == "request"
    }
    assert customer_id_sources == {
        "CCARE.customerId", "CMOB.customerId", "CRM.customerId", "PARTNERPORTAL.customerId",
    }
    assert any(
        mapping.source_field_id == "ESB.customerId" and mapping.target_field_id == "CUSTOMER360.customerId"
        for mapping in parsed.mappings
    )
    assert len(parsed.routing_rules) == 4


def test_int_08_workbook_models_one_source_fanning_out_to_three_targets():
    content = BytesIO((ARTIFACTS / "INT_08_Legacy_ESB_Mapping_Sheets.xlsx").read_bytes())
    parsed = parse_mapping_workbook(content, "INT_08")
    service_id_targets = {
        mapping.target_field_id for mapping in parsed.mappings
        if mapping.source_field_id == "ESB.serviceId" and mapping.direction == "request"
    }
    assert service_id_targets == {
        "BILLING.serviceId", "CRM.serviceId", "CUSTOMER360.serviceId",
    }
    assert any(
        mapping.source_field_id == "PROVISIONING.serviceId" and mapping.target_field_id == "ESB.serviceId"
        for mapping in parsed.mappings
    )
    assert len(parsed.routing_rules) == 4


def test_int_09_workbook_models_direct_derived_and_conditional_transformations():
    content = BytesIO((ARTIFACTS / "INT_09_Legacy_ESB_Mapping_Sheets.xlsx").read_bytes())
    parsed = parse_mapping_workbook(content, "INT_09")
    request_types = {
        mapping.mapping_type for mapping in parsed.mappings if mapping.direction == "request"
    }
    assert request_types == {"direct", "derived", "conditional"}
    assert any(
        mapping.source_field_id == "DIGITALSALES.customerTier"
        and mapping.target_field_id == "ESB.priorityTier"
        and mapping.mapping_type == "conditional"
        for mapping in parsed.mappings
    )
    assert any(
        mapping.source_field_id == "ESB.orderAmountPaise"
        and mapping.target_field_id == "ORDERMGMT.orderAmount"
        and mapping.mapping_type == "derived"
        for mapping in parsed.mappings
    )
    assert len(parsed.routing_rules) == 4
