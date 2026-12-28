"""Master batch dispatcher: registers tasks in PostgreSQL and publishes to RabbitMQ."""

from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path

import psycopg

from master.broker import RabbitMQConfig
from master.publisher import RabbitMQPublisher
from persistence.repositories import (
    create_run,
    finalize_run_if_complete,
    get_run_progress,
    recover_stale_processing_tasks,
    register_tasks,
)

logger = logging.getLogger(__name__)


def resolve_xml_files(input_dir: Path) -> list[Path]:
    """Return sorted XML files from <input_dir>/xml or <input_dir>."""
    xml_subdir = input_dir / "xml"
    target = xml_subdir if xml_subdir.is_dir() else input_dir
    files = sorted(target.glob("*.xml"))
    if not files:
        raise FileNotFoundError(f"No XML files found in '{input_dir}'")
    return files


def dispatch_batch(
    conn: psycopg.Connection,
    input_dir: Path,
    run_id: str | None = None,
    rmq_config: RabbitMQConfig | None = None,
) -> str:
    """Register a batch run and its tasks in PostgreSQL, then publish to RabbitMQ."""
    xml_files = resolve_xml_files(input_dir)
    actual_run_id = run_id or f"run-{uuid.uuid4().hex[:12]}"

    create_run(
        conn,
        run_id=actual_run_id,
        total_tasks=len(xml_files),
        input_dir=str(input_dir),
        status="running",
    )

    task_rows: list[tuple[str, str, str]] = []
    messages: list[dict] = []
    for path in xml_files:
        task_id = f"{actual_run_id}:{path.name}"
        doc_hint = path.stem
        task_rows.append((task_id, doc_hint, path.name))
        messages.append(
            {
                "run_id": actual_run_id,
                "task_id": task_id,
                "filename": path.name,
                "xml_path": str(path.resolve()),
                "xml_content": path.read_text(encoding="utf-8"),
            }
        )

    register_tasks(conn, run_id=actual_run_id, tasks=task_rows)

    with RabbitMQPublisher(rmq_config) as publisher:
        published = publisher.publish_batch(messages)

    logger.info("Dispatched run_id=%s with %d tasks", actual_run_id, published)
    return actual_run_id


def wait_for_run_completion(
    conn: psycopg.Connection,
    run_id: str,
    poll_interval: float = 0.25,
    timeout_seconds: float = 300.0,
    stale_seconds: int = 60,
) -> dict:
    """Poll PostgreSQL until all tasks in run_id reach a terminal state."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        progress = get_run_progress(conn, run_id)
        if progress["is_finished"]:
            finalize_run_if_complete(conn, run_id)
            return progress
        if stale_seconds > 0:
            recover_stale_processing_tasks(conn, run_id, stale_seconds=stale_seconds)
        time.sleep(poll_interval)

    raise TimeoutError(f"Timed out waiting for run_id={run_id} to complete")
