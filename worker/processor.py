"""Worker task processor combining shared XML validation with PostgreSQL idempotency."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import psycopg

from persistence.database import DatabaseConfig, get_connection
from persistence.repositories import (
    claim_task,
    mark_task_failed,
    save_result_idempotently,
)
from processor.validator import process_xml_string
from worker.consumer import PermanentTaskError

logger = logging.getLogger(__name__)


class WorkerTaskProcessor:
    """Processes one RabbitMQ task payload and persists its result idempotently."""

    def __init__(
        self,
        db_config: DatabaseConfig | None = None,
        max_retries: int = 3,
    ) -> None:
        self.db_config = db_config or DatabaseConfig.from_env()
        self.max_retries = max_retries
        self._conn: psycopg.Connection | None = None

    def _get_conn(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            self._conn = get_connection(self.db_config)
        return self._conn

    def close(self) -> None:
        """Close the PostgreSQL connection if open."""
        if self._conn is not None and not self._conn.closed:
            self._conn.close()
        self._conn = None

    def handle_message(self, payload: dict) -> None:
        """Validate message, run shared XML processor, and persist result once."""
        for required_key in ("run_id", "task_id", "filename"):
            if not payload.get(required_key):
                raise PermanentTaskError(f"Missing required key '{required_key}' in message")

        run_id: str = payload["run_id"]
        task_id: str = payload["task_id"]
        filename: str = payload["filename"]

        xml_content = payload.get("xml_content")
        if xml_content is None:
            xml_path = payload.get("xml_path")
            if not xml_path:
                raise PermanentTaskError("Message must include 'xml_content' or 'xml_path'")
            path = Path(xml_path)
            if not path.is_file():
                raise PermanentTaskError(f"XML file not found: {xml_path}")
            xml_content = path.read_text(encoding="utf-8")

        start = time.perf_counter()
        conn = self._get_conn()
        try:
            status = claim_task(conn, task_id)
            if status == "completed":
                logger.info("Task %s already completed; skipping duplicate delivery", task_id)
                return

            result = process_xml_string(xml_content, fallback_document_id=Path(filename).stem)
            result_dict = result.to_dict()
            result_dict["filename"] = filename

            inserted = save_result_idempotently(
                conn=conn,
                task_id=task_id,
                run_id=run_id,
                document_id=result.document_id,
                valid=result.valid,
                result_json=result_dict,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            logger.info(
                "Processed task=%s valid=%s inserted=%s duration_ms=%.2f",
                task_id,
                result.valid,
                inserted,
                elapsed_ms,
            )
        except PermanentTaskError:
            raise
        except Exception as exc:
            try:
                mark_task_failed(conn, task_id, str(exc), max_retries=self.max_retries)
            except Exception:
                self.close()
            raise
