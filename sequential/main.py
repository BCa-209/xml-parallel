"""Sequential reference processor for xml-parallel."""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from processor.validator import process_xml_file


def _resolve_xml_files(input_dir: Path) -> list[Path]:
    xml_subdir = input_dir / "xml"
    target = xml_subdir if xml_subdir.is_dir() else input_dir
    return sorted(target.glob("*.xml"))


def run_sequential(input_dir: Path, output_path: Path | None = None) -> dict:
    """Process all XML files in input_dir sequentially and return summary + results."""
    xml_files = _resolve_xml_files(input_dir)
    if not xml_files:
        raise FileNotFoundError(f"No XML files found in '{input_dir}'")

    start = time.perf_counter()
    records: list[dict] = []
    for path in xml_files:
        result = process_xml_file(path).to_dict()
        result["filename"] = path.name
        records.append(result)
    elapsed = time.perf_counter() - start

    # Sort deterministically for exact comparison with distributed runs.
    records.sort(key=lambda r: (r["document_id"], r["filename"]))

    id_counts = Counter(r["document_id"] for r in records if r["document_id"])
    duplicate_ids = sorted(doc_id for doc_id, count in id_counts.items() if count > 1)

    valid_count = sum(1 for r in records if r["valid"])
    invalid_count = len(records) - valid_count
    throughput = len(records) / elapsed if elapsed > 0 else 0.0

    payload = {
        "mode": "sequential",
        "input_dir": str(input_dir),
        "processed_documents": len(records),
        "valid_documents": valid_count,
        "invalid_documents": invalid_count,
        "duplicate_document_ids": duplicate_ids,
        "elapsed_seconds": round(elapsed, 6),
        "throughput_docs_per_sec": round(throughput, 2),
        "results": records,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return payload


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Procesador secuencial de referencia para comprobantes XML."
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Directorio del lote (contiene xml/ o archivos *.xml).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Ruta del archivo JSON de salida (por defecto: <input>/sequential_results.json).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    output_path = args.output or (args.input / "sequential_results.json")
    summary = run_sequential(input_dir=args.input, output_path=output_path)
    print(
        f"Secuencial completado: processed={summary['processed_documents']}, "
        f"valid={summary['valid_documents']}, invalid={summary['invalid_documents']}, "
        f"duplicates={len(summary['duplicate_document_ids'])}, "
        f"elapsed={summary['elapsed_seconds']:.4f}s, "
        f"throughput={summary['throughput_docs_per_sec']:.2f} docs/s"
    )
    print(f"Resultados guardados en '{output_path}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
