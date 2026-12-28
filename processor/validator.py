"""Stateless XML validation rules shared between sequential and worker modes."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from processor.models import ValidationResult
from processor.xml_parser import REQUIRED_FIELDS, parse_xml_file, parse_xml_string

ISSUER_PATTERN = re.compile(r"^\d{11}$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ALLOWED_CURRENCIES = frozenset({"PEN", "USD"})
TAX_RATE = Decimal("0.18")
TOLERANCE = Decimal("0.01")
TWO_PLACES = Decimal("0.01")


def _parse_decimal(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    try:
        val = Decimal(raw)
    except InvalidOperation:
        return None
    if not val.is_finite() or val < Decimal("0"):
        return None
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _is_valid_iso_date(raw: str | None) -> bool:
    if raw is None or not DATE_PATTERN.match(raw):
        return False
    try:
        date.fromisoformat(raw)
    except ValueError:
        return False
    return True


def process_xml_string(content: str, fallback_document_id: str = "") -> ValidationResult:
    """Parse and validate a single XML string using project business rules."""
    parsed = parse_xml_string(content)
    if parsed.malformed:
        return ValidationResult(
            document_id=fallback_document_id,
            valid=False,
            issuer_id=None,
            issue_date=None,
            currency=None,
            subtotal=None,
            tax=None,
            total=None,
            errors=["MALFORMED_XML"],
        )

    fields = parsed.fields
    errors: set[str] = set()

    for field in REQUIRED_FIELDS:
        if fields.get(field) is None:
            errors.add("MISSING_FIELD")

    document_id = fields.get("document_id") or fallback_document_id
    issuer_id = fields.get("issuer_id")
    issue_date = fields.get("issue_date")
    currency = fields.get("currency")

    if issuer_id is not None and not ISSUER_PATTERN.match(issuer_id):
        errors.add("INVALID_ISSUER_ID")

    if issue_date is not None and not _is_valid_iso_date(issue_date):
        errors.add("INVALID_DATE")

    if currency is not None and currency not in ALLOWED_CURRENCIES:
        errors.add("INVALID_CURRENCY")

    subtotal_dec = _parse_decimal(fields.get("subtotal"))
    tax_dec = _parse_decimal(fields.get("tax"))
    total_dec = _parse_decimal(fields.get("total"))

    for raw_key, dec_val in (
        ("subtotal", subtotal_dec),
        ("tax", tax_dec),
        ("total", total_dec),
    ):
        if fields.get(raw_key) is not None and dec_val is None:
            errors.add("INVALID_AMOUNT")

    if subtotal_dec is not None and tax_dec is not None and total_dec is not None:
        expected_tax = (subtotal_dec * TAX_RATE).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        if abs(tax_dec - expected_tax) > TOLERANCE:
            errors.add("ARITHMETIC_MISMATCH")
        elif abs((subtotal_dec + tax_dec) - total_dec) > TOLERANCE:
            errors.add("ARITHMETIC_MISMATCH")

    sorted_errors = sorted(errors)
    return ValidationResult(
        document_id=document_id,
        valid=len(sorted_errors) == 0,
        issuer_id=issuer_id,
        issue_date=issue_date,
        currency=currency,
        subtotal=float(subtotal_dec) if subtotal_dec is not None else None,
        tax=float(tax_dec) if tax_dec is not None else None,
        total=float(total_dec) if total_dec is not None else None,
        errors=sorted_errors,
    )


def process_xml_file(path: Path) -> ValidationResult:
    """Read, parse, and validate a single XML file."""
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return ValidationResult(
            document_id=path.stem,
            valid=False,
            issuer_id=None,
            issue_date=None,
            currency=None,
            subtotal=None,
            tax=None,
            total=None,
            errors=["MALFORMED_XML"],
        )
    return process_xml_string(content, fallback_document_id=path.stem)
