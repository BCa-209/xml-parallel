"""Integration tests for PostgreSQL persistence, idempotency, and transactions."""

from __future__ import annotations

import uuid

import psycopg
import pytest

from persistence.database import DatabaseConfig, apply_migrations, get_connection
from persistence.repositories import (
    claim_task,
    create_run,
    finalize_run_if_complete,
    get_consolidated_results,
    get_run_progress,
    mark_task_failed,
    recover_stale_processing_tasks,
    register_tasks,
    save_result_idempotently,
)


@pytest.fixture(scope="module")
def db_conn():
    cfg = DatabaseConfig.from_env()
    try:
        conn = get_connection(cfg)
    except psycopg.OperationalError as exc:
        pytest.skip(f"PostgreSQL not available at {cfg.host}:{cfg.port}: {exc}")
    apply_migrations(conn)
    yield conn
    conn.close()


def test_idempotent_result_insert_prevents_duplicates(db_conn: psycopg.Connection) -> None:
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    task_id = f"{run_id}:COMP-000001"
    create_run(db_conn, run_id=run_id, total_tasks=1)
    register_tasks(db_conn, run_id=run_id, tasks=[(task_id, "COMP-000001", "COMP-000001.xml")])

    assert claim_task(db_conn, task_id) == "processing"

    payload = {"document_id": "COMP-000001", "valid": True, "errors": []}
    first_insert = save_result_idempotently(
        db_conn,
        task_id=task_id,
        run_id=run_id,
        document_id="COMP-000001",
        valid=True,
        result_json=payload,
    )
    second_insert = save_result_idempotently(
        db_conn,
        task_id=task_id,
        run_id=run_id,
        document_id="COMP-000001",
        valid=True,
        result_json=payload,
    )

    assert first_insert is True
    assert second_insert is False

    results = get_consolidated_results(db_conn, run_id)
    assert len(results) == 1
    assert results[0]["document_id"] == "COMP-000001"

    progress = get_run_progress(db_conn, run_id)
    assert progress["completed"] == 1
    assert progress["is_finished"] is True
    assert finalize_run_if_complete(db_conn, run_id) is True


def test_transaction_rollback_leaves_no_partial_state(db_conn: psycopg.Connection) -> None:
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    task_id = f"{run_id}:COMP-000002"
    create_run(db_conn, run_id=run_id, total_tasks=1)
    register_tasks(db_conn, run_id=run_id, tasks=[(task_id, "COMP-000002", "COMP-000002.xml")])

    with pytest.raises(RuntimeError, match="simulated crash"):
        with db_conn.transaction():
            with db_conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO results (task_id, run_id, document_id, valid, result_json)
                    VALUES (%s, %s, %s, %s, %s::jsonb)
                    """,
                    (task_id, run_id, "COMP-000002", True, '{"document_id":"COMP-000002"}'),
                )
                raise RuntimeError("simulated crash")

    assert get_consolidated_results(db_conn, run_id) == []
    progress = get_run_progress(db_conn, run_id)
    assert progress["pending"] == 1
    assert progress["completed"] == 0


def test_retries_and_stale_recovery(db_conn: psycopg.Connection) -> None:
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    task_retry = f"{run_id}:COMP-000003"
    task_stale = f"{run_id}:COMP-000004"
    create_run(db_conn, run_id=run_id, total_tasks=2)
    register_tasks(
        db_conn,
        run_id=run_id,
        tasks=[
            (task_retry, "COMP-000003", "COMP-000003.xml"),
            (task_stale, "COMP-000004", "COMP-000004.xml"),
        ],
    )

    # Attempt 1 fails -> returns to pending
    claim_task(db_conn, task_retry)
    assert mark_task_failed(db_conn, task_retry, "transient error", max_retries=2) == "pending"

    # Attempt 2 fails -> reaches max_retries -> terminal 'failed'
    claim_task(db_conn, task_retry)
    assert mark_task_failed(db_conn, task_retry, "permanent error", max_retries=2) == "failed"

    # Stale processing task recovery
    claim_task(db_conn, task_stale)
    with db_conn.transaction():
        with db_conn.cursor() as cur:
            cur.execute(
                "UPDATE tasks SET updated_at = NOW() - INTERVAL '120 seconds' WHERE task_id = %s",
                (task_stale,),
            )
    recovered = recover_stale_processing_tasks(db_conn, run_id=run_id, stale_seconds=60)
    assert recovered == 1
    progress = get_run_progress(db_conn, run_id)
    assert progress["pending"] == 1
    assert progress["failed"] == 1
