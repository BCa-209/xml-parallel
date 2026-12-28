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


def record_execution_and_metrics(
    conn: psycopg.Connection,
    ejecucion_id: str,
    tipo: str,
    estado: str,
    total_documentos: int,
    workers: int,
    duracion_segundos: float | None,
    procesados: int,
    validos: int,
    invalidos: int,
    fallidos: int,
    throughput: float | None = None,
    speedup: float | None = None,
    eficiencia: float | None = None,
    version_codigo: str | None = None,
    configuracion: dict | None = None,
) -> None:
    """Persist an execution record and its derived metrics in a single transaction."""
    cfg_json = json.dumps(configuracion or {})
    metric_id = f"met-{ejecucion_id}"
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ejecuciones (
                    id, tipo, estado, total_documentos, workers,
                    fin, duracion_segundos, version_codigo, configuracion
                )
                VALUES (
                    %s, %s, %s, %s, %s,
                    CASE WHEN %s IN ('completada', 'fallida') THEN NOW() ELSE NULL END,
                    %s, %s, %s::jsonb
                )
                ON CONFLICT (id) DO UPDATE SET
                    estado = EXCLUDED.estado,
                    fin = EXCLUDED.fin,
                    duracion_segundos = EXCLUDED.duracion_segundos,
                    configuracion = EXCLUDED.configuracion
                """,
                (
                    ejecucion_id,
                    tipo,
                    estado,
                    total_documentos,
                    workers,
                    estado,
                    duracion_segundos,
                    version_codigo,
                    cfg_json,
                ),
            )
            cur.execute(
                """
                INSERT INTO metricas_ejecucion (
                    id, ejecucion_id, procesados, validos, invalidos, fallidos,
                    throughput, speedup, eficiencia
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (ejecucion_id) DO UPDATE SET
                    procesados = EXCLUDED.procesados,
                    validos = EXCLUDED.validos,
                    invalidos = EXCLUDED.invalidos,
                    fallidos = EXCLUDED.fallidos,
                    throughput = EXCLUDED.throughput,
                    speedup = EXCLUDED.speedup,
                    eficiencia = EXCLUDED.eficiencia
                """,
                (
                    metric_id,
                    ejecucion_id,
                    procesados,
                    validos,
                    invalidos,
                    fallidos,
                    throughput,
                    speedup,
                    eficiencia,
                ),
            )


def _row_to_execution_dict(row: tuple) -> dict:
    (
        eid,
        tipo,
        estado,
        total_docs,
        workers,
        inicio,
        fin,
        duracion,
        version_codigo,
        configuracion,
        procesados,
        validos,
        invalidos,
        fallidos,
        throughput,
        speedup,
        eficiencia,
    ) = row
    metricas = None
    if procesados is not None:
        metricas = {
            "procesados": procesados,
            "validos": validos,
            "invalidos": invalidos,
            "fallidos": fallidos,
            "throughput": throughput,
            "speedup": speedup,
            "eficiencia": eficiencia,
        }
    return {
        "id": eid,
        "tipo": tipo,
        "estado": estado,
        "total_documentos": total_docs,
        "workers": workers,
        "inicio": inicio,
        "fin": fin,
        "duracion_segundos": duracion,
        "version_codigo": version_codigo,
        "configuracion": configuracion or {},
        "metricas": metricas,
    }


def list_executions(
    conn: psycopg.Connection,
    tipo: str | None = None,
    total_documentos: int | None = None,
    workers: int | None = None,
    estado: str | None = None,
    fecha_desde=None,
    fecha_hasta=None,
) -> list[dict]:
    """Query executions with optional filters."""
    clauses: list[str] = []
    params: list = []

    if tipo is not None:
        clauses.append("e.tipo = %s")
        params.append(tipo)
    if total_documentos is not None:
        clauses.append("e.total_documentos = %s")
        params.append(total_documentos)
    if workers is not None:
        clauses.append("e.workers = %s")
        params.append(workers)
    if estado is not None:
        clauses.append("e.estado = %s")
        params.append(estado)
    if fecha_desde is not None:
        clauses.append("e.inicio >= %s")
        params.append(fecha_desde)
    if fecha_hasta is not None:
        clauses.append("e.inicio <= %s")
        params.append(fecha_hasta)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT
            e.id, e.tipo, e.estado, e.total_documentos, e.workers,
            e.inicio, e.fin, e.duracion_segundos, e.version_codigo, e.configuracion,
            m.procesados, m.validos, m.invalidos, m.fallidos,
            m.throughput, m.speedup, m.eficiencia
        FROM ejecuciones e
        LEFT JOIN metricas_ejecucion m ON m.ejecucion_id = e.id
        {where_sql}
        ORDER BY e.inicio DESC, e.id ASC
    """
    with conn.cursor() as cur:
        cur.execute(query, params)
        return [_row_to_execution_dict(r) for r in cur.fetchall()]


def get_execution_detail(conn: psycopg.Connection, exec_id: str) -> dict | None:
    """Return one execution and its metrics by ID, or None if missing."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                e.id, e.tipo, e.estado, e.total_documentos, e.workers,
                e.inicio, e.fin, e.duracion_segundos, e.version_codigo, e.configuracion,
                m.procesados, m.validos, m.invalidos, m.fallidos,
                m.throughput, m.speedup, m.eficiencia
            FROM ejecuciones e
            LEFT JOIN metricas_ejecucion m ON m.ejecucion_id = e.id
            WHERE e.id = %s
            """,
            (exec_id,),
        )
        row = cur.fetchone()
    return _row_to_execution_dict(row) if row is not None else None


def get_comparable_executions(
    conn: psycopg.Connection,
    total_documentos: int | None = None,
) -> list[dict]:
    """Return completed executions with speedup/efficiency computed only against matching sequential runs."""
    rows = list_executions(
        conn,
        total_documentos=total_documentos,
        estado="completada",
    )

    # Compute sequential baseline mean duration per dataset size.
    seq_by_size: dict[int, list[float]] = {}
    for r in rows:
        if r["tipo"] == "secuencial" and r["duracion_segundos"] and r["duracion_segundos"] > 0:
            seq_by_size.setdefault(r["total_documentos"], []).append(r["duracion_segundos"])

    seq_baseline: dict[int, float] = {
        size: sum(vals) / len(vals) for size, vals in seq_by_size.items() if vals
    }

    comparable: list[dict] = []
    for r in rows:
        dur = r["duracion_segundos"]
        m = r["metricas"] or {}
        if dur is None or dur <= 0:
            continue

        procesados = int(m.get("procesados", 0))
        throughput = round(procesados / dur, 2) if dur > 0 else None

        size = r["total_documentos"]
        baseline = seq_baseline.get(size)
        if r["tipo"] == "secuencial":
            speedup = 1.0 if baseline is not None else None
            eficiencia = 100.0 if baseline is not None else None
        elif baseline is not None and r["workers"] > 0:
            spd = baseline / dur
            speedup = round(spd, 4)
            eficiencia = round((spd / r["workers"]) * 100.0, 2)
        else:
            # Rule RF-11 & 7.5: do not substitute missing baseline with 0.
            speedup = None
            eficiencia = None

        comparable.append(
            {
                "id": r["id"],
                "tipo": r["tipo"],
                "total_documentos": size,
                "workers": r["workers"],
                "duracion_segundos": dur,
                "procesados": procesados,
                "validos": int(m.get("validos", 0)),
                "invalidos": int(m.get("invalidos", 0)),
                "throughput": throughput,
                "speedup": speedup,
                "eficiencia": eficiencia,
            }
        )
    return comparable

