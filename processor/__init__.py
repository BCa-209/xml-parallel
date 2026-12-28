"""Shared XML parsing and validation package for xml-parallel."""

from processor.models import ValidationResult
from processor.validator import process_xml_file, process_xml_string

__all__ = ["ValidationResult", "process_xml_file", "process_xml_string"]
