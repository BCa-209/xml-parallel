"""Unit tests for shared XML parser and business-rule validator."""

from __future__ import annotations

from processor.validator import process_xml_string

VALID_XML = """<?xml version="1.0" encoding="UTF-8"?>
<comprobante>
  <document_id>COMP-000001</document_id>
  <issuer_id>20123456789</issuer_id>
  <issue_date>2026-01-15</issue_date>
  <currency>PEN</currency>
  <subtotal>100.00</subtotal>
  <tax>18.00</tax>
  <total>118.00</total>
</comprobante>
"""


def test_valid_xml_passes() -> None:
    res = process_xml_string(VALID_XML)
    assert res.valid is True
    assert res.errors == []
    assert res.document_id == "COMP-000001"
    assert res.subtotal == 100.00
    assert res.tax == 18.00
    assert res.total == 118.00


def test_malformed_xml_returns_error() -> None:
    bad_xml = "<comprobante><document_id>COMP-000001</document_id>"
    res = process_xml_string(bad_xml, fallback_document_id="COMP-000001")
    assert res.valid is False
    assert res.errors == ["MALFORMED_XML"]
    assert res.document_id == "COMP-000001"


def test_missing_field_detected() -> None:
    missing_xml = VALID_XML.replace("  <issue_date>2026-01-15</issue_date>\n", "")
    res = process_xml_string(missing_xml)
    assert res.valid is False
    assert "MISSING_FIELD" in res.errors


def test_invalid_issuer_id_detected() -> None:
    bad_issuer = VALID_XML.replace("20123456789", "12345")
    res = process_xml_string(bad_issuer)
    assert res.valid is False
    assert "INVALID_ISSUER_ID" in res.errors


def test_invalid_date_detected() -> None:
    bad_date = VALID_XML.replace("2026-01-15", "2026-02-30")
    res = process_xml_string(bad_date)
    assert res.valid is False
    assert "INVALID_DATE" in res.errors


def test_invalid_currency_detected() -> None:
    bad_curr = VALID_XML.replace("PEN", "EUR")
    res = process_xml_string(bad_curr)
    assert res.valid is False
    assert "INVALID_CURRENCY" in res.errors


def test_invalid_amount_detected() -> None:
    neg_total = VALID_XML.replace("<total>118.00</total>", "<total>-118.00</total>")
    res = process_xml_string(neg_total)
    assert res.valid is False
    assert "INVALID_AMOUNT" in res.errors


def test_arithmetic_mismatch_detected() -> None:
    bad_total = VALID_XML.replace("<total>118.00</total>", "<total>128.00</total>")
    res = process_xml_string(bad_total)
    assert res.valid is False
    assert "ARITHMETIC_MISMATCH" in res.errors
