"""Reproducible synthetic XML generator for xml-parallel."""

from __future__ import annotations

import argparse
import csv
import json
import random
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "comprobante.xml"
DEFAULT_TEMPLATE = TEMPLATE_PATH.read_text(encoding="utf-8")

INVALID_CASE_TYPES = (
    "malformed_xml",
    "missing_field",
    "invalid_amount",
    "arithmetic_mismatch",
    "duplicate_id",
    "invalid_date",
)

CURRENCIES = ("PEN", "USD")
TAX_RATE = Decimal("0.18")
TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True)
class DocumentRecord:
    """Metadata and expected outcome for one generated XML document."""

    filename: str
    document_id: str
    expected_valid: bool
    case_type: str
    issuer_id: str
    issue_date: str
    currency: str
    subtotal: str
    tax: str
    total: str


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _random_valid_fields(rng: random.Random, index: int) -> dict[str, str]:
    document_id = f"COMP-{index:06d}"
    issuer_id = f"20{rng.randint(100000000, 999999999)}"
    base_date = date(2026, 1, 1) + timedelta(days=rng.randint(0, 364))
    currency = rng.choice(CURRENCIES)
    subtotal = _quantize(Decimal(rng.randint(1000, 500000)) / Decimal("100"))
    tax = _quantize(subtotal * TAX_RATE)
    total = _quantize(subtotal + tax)
    return {
        "document_id": document_id,
        "issuer_id": issuer_id,
        "issue_date": base_date.isoformat(),
        "currency": currency,
        "subtotal": f"{subtotal:.2f}",
        "tax": f"{tax:.2f}",
        "total": f"{total:.2f}",
    }


def _render_xml(fields: dict[str, str], template: str = DEFAULT_TEMPLATE) -> str:
    return template.format(**fields)


def _render_without_field(fields: dict[str, str], missing_field: str) -> str:
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<comprobante>"]
    for key, value in fields.items():
        if key != missing_field:
            lines.append(f"  <{key}>{value}</{key}>")
    lines.append("</comprobante>")
    return "\n".join(lines) + "\n"


def _build_case(
    rng: random.Random,
    index: int,
    case_type: str,
    seen_valid_ids: list[str],
) -> tuple[str, DocumentRecord]:
    fields = _random_valid_fields(rng, index)
    filename = f"COMP-{index:06d}.xml"
    expected_valid = case_type == "valid"

    if case_type == "valid":
        xml_content = _render_xml(fields)
        seen_valid_ids.append(fields["document_id"])
    elif case_type == "malformed_xml":
        # Drop closing root tag so XML parser fails reliably.
        xml_content = _render_xml(fields).replace("</comprobante>", "<unclosed_tag>")
    elif case_type == "missing_field":
        target = rng.choice(("document_id", "issue_date", "subtotal", "total"))
        xml_content = _render_without_field(fields, target)
        if target == "document_id":
            fields["document_id"] = ""
        else:
            fields[target] = ""
    elif case_type == "invalid_amount":
        if rng.random() < 0.5:
            fields["total"] = f"-{fields['total']}"
        else:
            fields["subtotal"] = "INVALID_NUM"
        xml_content = _render_xml(fields)
    elif case_type == "arithmetic_mismatch":
        wrong_total = _quantize(Decimal(fields["total"]) + Decimal("10.00"))
        fields["total"] = f"{wrong_total:.2f}"
        xml_content = _render_xml(fields)
    elif case_type == "duplicate_id":
        if seen_valid_ids:
            fields["document_id"] = rng.choice(seen_valid_ids)
        else:
            fields["document_id"] = "COMP-000001"
        xml_content = _render_xml(fields)
    elif case_type == "invalid_date":
        fields["issue_date"] = rng.choice(("2026-02-30", "15/01/2026", "not-a-date"))
        xml_content = _render_xml(fields)
    else:
        raise ValueError(f"Unsupported case_type: {case_type}")

    record = DocumentRecord(
        filename=filename,
        document_id=fields["document_id"],
        expected_valid=expected_valid,
        case_type=case_type,
        issuer_id=fields["issuer_id"],
        issue_date=fields["issue_date"],
        currency=fields["currency"],
        subtotal=fields["subtotal"],
        tax=fields["tax"],
        total=fields["total"],
    )
    return xml_content, record


def _build_case_plan(count: int, invalid_ratio: float, rng: random.Random) -> list[str]:
    if count < 0:
        raise ValueError("count must be non-negative")
    if not 0.0 <= invalid_ratio <= 1.0:
        raise ValueError("invalid_ratio must be between 0.0 and 1.0")

    invalid_count = int(round(count * invalid_ratio))
    valid_count = count - invalid_count

    plan: list[str] = ["valid"] * valid_count
    for i in range(invalid_count):
        plan.append(INVALID_CASE_TYPES[i % len(INVALID_CASE_TYPES)])

    # Ensure index 1 is valid if possible so duplicate_id has an existing ID to reference.
    if count > 0 and valid_count > 0:
        plan.remove("valid")
        rng.shuffle(plan)
        plan.insert(0, "valid")
    else:
        rng.shuffle(plan)

    return plan


def generate_batch(
    output_dir: Path,
    count: int = 100,
    seed: int = 42,
    invalid_ratio: float = 0.20,
) -> dict:
    """Generate a reproducible batch of synthetic XML documents and manifests."""
    rng = random.Random(seed)
    xml_dir = output_dir / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)

    case_plan = _build_case_plan(count, invalid_ratio, rng)
    seen_valid_ids: list[str] = []
    records: list[DocumentRecord] = []
    case_breakdown: dict[str, int] = {}

    for index, case_type in enumerate(case_plan, start=1):
        xml_content, record = _build_case(rng, index, case_type, seen_valid_ids)
        (xml_dir / record.filename).write_text(xml_content, encoding="utf-8")
        records.append(record)
        case_breakdown[case_type] = case_breakdown.get(case_type, 0) + 1

    valid_total = sum(1 for r in records if r.expected_valid)
    invalid_total = len(records) - valid_total

    manifest = {
        "count": len(records),
        "seed": seed,
        "invalid_ratio": invalid_ratio,
        "summary": {
            "valid": valid_total,
            "invalid": invalid_total,
            "by_case_type": dict(sorted(case_breakdown.items())),
        },
        "documents": [asdict(r) for r in records],
    }

    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    csv_path = output_dir / "manifest.csv"
    fieldnames = list(DocumentRecord.__dataclass_fields__.keys())
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in records:
            writer.writerow(asdict(r))

    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generador reproducible de comprobantes XML sintéticos."
    )
    parser.add_argument(
        "--count",
        type=int,
        default=100,
        help="Cantidad de comprobantes XML a generar (ej. 100, 10000, 25000, 50000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Semilla aleatoria para reproducibilidad.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Directorio de salida para el lote (por defecto: data/run_<count>_seed_<seed>).",
    )
    parser.add_argument(
        "--invalid-ratio",
        type=float,
        default=0.20,
        help="Proporción de documentos inválidos entre 0.0 y 1.0 (por defecto: 0.20).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    output_dir = args.output or Path("data") / f"run_{args.count}_seed_{args.seed}"
    manifest = generate_batch(
        output_dir=output_dir,
        count=args.count,
        seed=args.seed,
        invalid_ratio=args.invalid_ratio,
    )
    summary = manifest["summary"]
    print(
        f"Lote generado en '{output_dir}': total={manifest['count']}, "
        f"valid={summary['valid']}, invalid={summary['invalid']}, "
        f"seed={manifest['seed']}"
    )
    print(f"Desglose: {summary['by_case_type']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
