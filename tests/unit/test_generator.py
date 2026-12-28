"""Unit tests for the synthetic XML generator."""

from __future__ import annotations

import csv
import json
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

from generator.generate import INVALID_CASE_TYPES, generate_batch


def test_generate_batch_exact_count_and_manifests(tmp_path: Path) -> None:
    out_dir = tmp_path / "batch_100"
    manifest = generate_batch(output_dir=out_dir, count=100, seed=42, invalid_ratio=0.20)

    xml_files = list((out_dir / "xml").glob("*.xml"))
    assert len(xml_files) == 100
    assert manifest["count"] == 100
    assert manifest["summary"]["valid"] == 80
    assert manifest["summary"]["invalid"] == 20

    loaded_json = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert loaded_json["count"] == 100

    with (out_dir / "manifest.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 100


def test_generate_batch_reproducibility(tmp_path: Path) -> None:
    run_a = tmp_path / "run_a"
    run_b = tmp_path / "run_b"

    generate_batch(output_dir=run_a, count=50, seed=1234, invalid_ratio=0.20)
    generate_batch(output_dir=run_b, count=50, seed=1234, invalid_ratio=0.20)

    assert (run_a / "manifest.json").read_text(encoding="utf-8") == (
        run_b / "manifest.json"
    ).read_text(encoding="utf-8")
    assert (run_a / "manifest.csv").read_text(encoding="utf-8") == (
        run_b / "manifest.csv"
    ).read_text(encoding="utf-8")

    files_a = sorted((run_a / "xml").glob("*.xml"))
    files_b = sorted((run_b / "xml").glob("*.xml"))
    assert [p.name for p in files_a] == [p.name for p in files_b]
    for fa, fb in zip(files_a, files_b):
        assert fa.read_text(encoding="utf-8") == fb.read_text(encoding="utf-8")


def test_generate_batch_covers_all_case_types_and_valid_math(tmp_path: Path) -> None:
    out_dir = tmp_path / "all_cases"
    manifest = generate_batch(output_dir=out_dir, count=60, seed=99, invalid_ratio=0.30)

    by_case = manifest["summary"]["by_case_type"]
    assert "valid" in by_case
    for case_type in INVALID_CASE_TYPES:
        assert by_case.get(case_type, 0) > 0

    for doc in manifest["documents"]:
        xml_text = (out_dir / "xml" / doc["filename"]).read_text(encoding="utf-8")
        if doc["case_type"] == "malformed_xml":
            try:
                ET.fromstring(xml_text)
                raise AssertionError("Expected malformed XML to fail parsing")
            except ET.ParseError:
                pass
        elif doc["case_type"] == "valid":
            root = ET.fromstring(xml_text)
            subtotal = Decimal(root.findtext("subtotal"))
            tax = Decimal(root.findtext("tax"))
            total = Decimal(root.findtext("total"))
            assert subtotal + tax == total
            assert tax == (subtotal * Decimal("0.18")).quantize(Decimal("0.01"))
