"""PostgreSQL persistence layer for xml-parallel."""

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

__all__ = [
    "DatabaseConfig",
    "apply_migrations",
    "get_connection",
    "create_run",
    "register_tasks",
    "claim_task",
    "save_result_idempotently",
    "mark_task_failed",
    "recover_stale_processing_tasks",
    "get_run_progress",
    "finalize_run_if_complete",
    "get_consolidated_results",
]
