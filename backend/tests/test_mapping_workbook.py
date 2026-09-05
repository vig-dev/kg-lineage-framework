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
