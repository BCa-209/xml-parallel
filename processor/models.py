"""Normalized data models for XML invoice validation results."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ValidationResult:
    """Normalized validation outcome for a single XML document."""

    document_id: str
    valid: bool
    issuer_id: str | None
    issue_date: str | None
    currency: str | None
    subtotal: float | None
    tax: float | None
    total: float | None
    errors: list[str]

    def to_dict(self) -> dict:
        """Return a JSON-serializable dictionary matching the result contract."""
        return asdict(self)
