"""Verify PostgreSQL integrity and exact logical equivalence against sequential reference."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from persistence.database import DatabaseConfig, get_connection
from persistence.repositories import get_consolidated_results, get_run_progress


def verify_run(run_id: str, sequential_json: Path, distributed_json: Path | None = None) -> int:
    seq_data = json.loads(sequential_json.read_text(encoding="utf-8"))
    seq_results = seq_data["results"]

    with get_connection(DatabaseConfig.from_env()) as conn:
        progress = get_run_progress(conn, run_id)
        db_results = get_consolidated_results(conn, run_id)

        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*), COUNT(DISTINCT task_id)
                FROM results
                WHERE run_id = %s
                """,
                (run_id,),
            )
            total_rows, unique_tasks = cur.fetchone()

    db_results.sort(key=lambda r: (r["document_id"], r["filename"]))

    print(f"Run ID: {run_id}")
    print(f"Progress: {progress}")
    print(f"DB results: total_rows={total_rows}, unique_tasks={unique_tasks}")
    print(f"Duplicates in DB: {total_rows - unique_tasks}")

    assert total_rows == unique_tasks, "Duplicate task_id rows detected in results!"
    assert progress["pending"] == 0 and progress["processing"] == 0, "Non-terminal tasks remain!"
    assert db_results == seq_results, "Distributed results differ from sequential reference!"

    if distributed_json is not None and distributed_json.is_file():
        dist_data = json.loads(distributed_json.read_text(encoding="utf-8"))
        assert dist_data["results"] == seq_results, "Distributed JSON differs from sequential!"

    print("INTEGRITY CHECK PASSED: 0 duplicates, 0 lost tasks, 100% match with sequential.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verificar integridad de un run en PostgreSQL.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--sequential-json", type=Path, required=True)
    parser.add_argument("--distributed-json", type=Path, default=None)
    args = parser.parse_args()
    return verify_run(args.run_id, args.sequential_json, args.distributed_json)


if __name__ == "__main__":
    sys.exit(main())
