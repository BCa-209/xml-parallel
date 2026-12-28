"""Integration tests for the sequential reference processor."""

from __future__ import annotations

import json
from pathlib import Path

from generator.generate import generate_batch
from sequential.main import run_sequential


def test_sequential_processes_batch_deterministically(tmp_path: Path) -> None:
    batch_dir = tmp_path / "batch_100"
    generate_batch(output_dir=batch_dir, count=100, seed=42, invalid_ratio=0.20)

    out_1 = tmp_path / "seq_1.json"
    out_2 = tmp_path / "seq_2.json"

    summary_1 = run_sequential(input_dir=batch_dir, output_path=out_1)
    summary_2 = run_sequential(input_dir=batch_dir, output_path=out_2)

    assert summary_1["processed_documents"] == 100
    assert summary_1["valid_documents"] + summary_1["invalid_documents"] == 100
    assert len(summary_1["duplicate_document_ids"]) > 0
    assert summary_1["results"] == summary_2["results"]

    saved = json.loads(out_1.read_text(encoding="utf-8"))
    assert len(saved["results"]) == 100
