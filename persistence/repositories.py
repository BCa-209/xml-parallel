"""Transactional and idempotent data access operations."""

from __future__ import annotations

import json
from typing import Iterable

import psycopg


def create_run(
    conn: psycopg.Connection,
    run_id: str,
    total_tasks: int,
    input_dir: str | None = None,
    status: str = "running",
) -> None:
    """Insert a new batch run record."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO runs (run_id, status, total_tasks, input_dir)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (run_id) DO NOTHING
                """,
                (run_id, status, total_tasks, input_dir),
            )


def register_tasks(
    conn: psycopg.Connection,
    run_id: str,
    tasks: Iterable[tuple[str, str, str]],
) -> int:
    """Register (task_id, document_id, filename) rows in pending state."""
    rows = [(task_id, run_id, doc_id, filename) for task_id, doc_id, filename in tasks]
    if not rows:
        return 0
    with conn.transaction():
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO tasks (task_id, run_id, document_id, filename, status)
                VALUES (%s, %s, %s, %s, 'pending')
                ON CONFLICT (task_id) DO NOTHING
                """,
                rows,
            )
    return len(rows)


def claim_task(conn: psycopg.Connection, task_id: str) -> str | None:
    """Transition a non-terminal task to 'processing' and increment attempts."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE tasks
                SET status = 'processing',
                    attempts = attempts + 1,
                    updated_at = NOW()
                WHERE task_id = %s
                  AND status IN ('pending', 'processing')
                RETURNING status
                """,
                (task_id,),
            )
            row = cur.fetchone()
            if row is not None:
                return row[0]

            cur.execute("SELECT status FROM tasks WHERE task_id = %s", (task_id,))
            existing = cur.fetchone()
            return existing[0] if existing is not None else None


def save_result_idempotently(
    conn: psycopg.Connection,
    task_id: str,
    run_id: str,
    document_id: str,
    valid: bool,
    result_json: dict,
) -> bool:
    """Persist result once and mark task completed in a single transaction.

    Returns True if a new result row was inserted, False if it already existed.
    """
    payload = json.dumps(result_json)
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO results (task_id, run_id, document_id, valid, result_json)
                VALUES (%s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (task_id) DO NOTHING
                RETURNING id
                """,
                (task_id, run_id, document_id, valid, payload),
            )
            inserted = cur.fetchone() is not None
            cur.execute(
                """
                UPDATE tasks
                SET status = 'completed',
                    last_error = NULL,
                    updated_at = NOW()
                WHERE task_id = %s
                """,
                (task_id,),
            )
    return inserted


def mark_task_failed(
    conn: psycopg.Connection,
    task_id: str,
    error_message: str,
    max_retries: int = 3,
) -> str:
    """Record a task failure; move to 'failed' once attempts reach max_retries."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE tasks
                SET status = CASE
                        WHEN attempts >= %s THEN 'failed'
                        ELSE 'pending'
                    END,
                    last_error = %s,
                    updated_at = NOW()
                WHERE task_id = %s
                  AND status <> 'completed'
                RETURNING status
                """,
                (max_retries, error_message[:500], task_id),
            )
            row = cur.fetchone()
            return row[0] if row is not None else "unknown"


def recover_stale_processing_tasks(
    conn: psycopg.Connection,
    run_id: str,
    stale_seconds: int = 60,
) -> int:
    """Reset tasks stuck in 'processing' beyond stale_seconds back to 'pending'."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE tasks
                SET status = 'pending',
                    updated_at = NOW()
                WHERE run_id = %s
                  AND status = 'processing'
                  AND updated_at < NOW() - (%s * INTERVAL '1 second')
                """,
                (run_id, stale_seconds),
            )
            return cur.rowcount


def get_run_progress(conn: psycopg.Connection, run_id: str) -> dict:
    """Return task counts per status for a given run_id."""
    counts = {"pending": 0, "processing": 0, "completed": 0, "failed": 0}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT status, COUNT(*)
            FROM tasks
            WHERE run_id = %s
            GROUP BY status
            """,
            (run_id,),
        )
        for status, count in cur.fetchall():
            counts[status] = int(count)

    total = sum(counts.values())
    terminal = counts["completed"] + counts["failed"]
    return {
        "run_id": run_id,
        "total": total,
        **counts,
        "is_finished": total > 0 and terminal == total,
    }


def finalize_run_if_complete(conn: psycopg.Connection, run_id: str) -> bool:
    """Mark the run as completed when all its tasks are in a terminal state."""
    progress = get_run_progress(conn, run_id)
    if not progress["is_finished"]:
        return False

    final_status = "completed"
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE runs
                SET status = %s,
                    finished_at = NOW()
                WHERE run_id = %s
                  AND status <> 'completed'
                """,
                (final_status, run_id),
            )
    return True


def get_consolidated_results(conn: psycopg.Connection, run_id: str) -> list[dict]:
    """Return all consolidated result_json payloads sorted deterministically."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT result_json
            FROM results
            WHERE run_id = %s
            ORDER BY document_id ASC, task_id ASC
            """,
            (run_id,),
        )
        return [row[0] for row in cur.fetchall()]
