"""Master result aggregator: consolidates PostgreSQL results into a batch summary."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import psycopg

from persistence.repositories import get_consolidated_results, get_run_progress


def consolidate_run(
    conn: psycopg.Connection,
    run_id: str,
    elapsed_seconds: float,
    input_dir: str = "",
    output_path: Path | None = None,
) -> dict:
    """Fetch results from PostgreSQL, sort deterministically, and build summary."""
    progress = get_run_progress(conn, run_id)
    records = get_consolidated_results(conn, run_id)
    records.sort(key=lambda r: (r["document_id"], r["filename"]))

    id_counts = Counter(r["document_id"] for r in records if r["document_id"])
    duplicate_ids = sorted(doc_id for doc_id, count in id_counts.items() if count > 1)

    valid_count = sum(1 for r in records if r["valid"])
    invalid_count = len(records) - valid_count
    throughput = len(records) / elapsed_seconds if elapsed_seconds > 0 else 0.0

    payload = {
        "mode": "distributed",
        "run_id": run_id,
        "input_dir": input_dir,
        "processed_documents": len(records),
        "valid_documents": valid_count,
        "invalid_documents": invalid_count,
        "failed_tasks": progress["failed"],
        "duplicate_document_ids": duplicate_ids,
        "elapsed_seconds": round(elapsed_seconds, 6),
        "throughput_docs_per_sec": round(throughput, 2),
        "results": records,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return payload
