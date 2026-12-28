"""XML parsing helpers for synthetic invoice documents."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

REQUIRED_FIELDS = (
    "document_id",
    "issuer_id",
    "issue_date",
    "currency",
    "subtotal",
    "tax",
    "total",
)


@dataclass(frozen=True)
class ParsedXML:
    """Raw extracted fields from an XML document, or a parse failure flag."""

    malformed: bool
    fields: dict[str, str | None]


def parse_xml_string(content: str) -> ParsedXML:
    """Parse an XML string and extract expected comprobante fields."""
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return ParsedXML(malformed=True, fields={})

    if root.tag != "comprobante":
        return ParsedXML(malformed=True, fields={})

    fields: dict[str, str | None] = {}
    for field in REQUIRED_FIELDS:
        elem = root.find(field)
        if elem is None or elem.text is None:
            fields[field] = None
        else:
            stripped = elem.text.strip()
            fields[field] = stripped if stripped else None

    return ParsedXML(malformed=False, fields=fields)


def parse_xml_file(path: Path) -> ParsedXML:
    """Read and parse an XML file from disk."""
    content = path.read_text(encoding="utf-8")
    return parse_xml_string(content)
