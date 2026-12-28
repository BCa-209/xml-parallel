"""FastAPI routers for executions, metrics, comparisons, CSV export, and infra status."""

from __future__ import annotations

import csv
import io
import os
import socket
from datetime import datetime, timezone

import psycopg
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from backend.app.schemas.ejecuciones import (
    ComparacionOut,
    EjecucionSummaryOut,
    InfraestructuraEstadoOut,
    MetricasOut,
)
from persistence.database import DatabaseConfig, apply_migrations, get_connection
from persistence.repositories import (
    get_comparable_executions,
    get_execution_detail,
    list_executions,
)

router = APIRouter(prefix="/api", tags=["dashboard"])


def _db_conn() -> psycopg.Connection:
    conn = get_connection(DatabaseConfig.from_env())
    apply_migrations(conn)
    return conn


@router.get("/health")
def health() -> dict[str, str]:
    try:
        with _db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return {"status": "ok", "database": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc


@router.get("/ejecuciones", response_model=list[EjecucionSummaryOut])
def get_ejecuciones(
    tipo: str | None = Query(default=None),
    total_documentos: int | None = Query(default=None, ge=1),
    workers: int | None = Query(default=None, ge=0),
    estado: str | None = Query(default=None),
    fecha_desde: datetime | None = Query(default=None),
    fecha_hasta: datetime | None = Query(default=None),
) -> list[EjecucionSummaryOut]:
    with _db_conn() as conn:
        rows = list_executions(
            conn,
            tipo=tipo,
            total_documentos=total_documentos,
            workers=workers,
            estado=estado,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
        )
    return [EjecucionSummaryOut(**r) for r in rows]


@router.get("/ejecuciones/{ejecucion_id}", response_model=EjecucionSummaryOut)
def get_ejecucion(ejecucion_id: str) -> EjecucionSummaryOut:
    with _db_conn() as conn:
        detail = get_execution_detail(conn, ejecucion_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Ejecución '{ejecucion_id}' no encontrada")
    return EjecucionSummaryOut(**detail)


@router.get("/ejecuciones/{ejecucion_id}/metricas", response_model=MetricasOut)
def get_ejecucion_metricas(ejecucion_id: str) -> MetricasOut:
    with _db_conn() as conn:
        detail = get_execution_detail(conn, ejecucion_id)
    if detail is None or detail.get("metricas") is None:
        raise HTTPException(
            status_code=404,
            detail=f"Métricas para ejecución '{ejecucion_id}' no encontradas",
        )
    return MetricasOut(**detail["metricas"])


@router.get("/comparaciones", response_model=list[ComparacionOut])
def get_comparaciones(
    total_documentos: int | None = Query(default=None, ge=1),
) -> list[ComparacionOut]:
    with _db_conn() as conn:
        rows = get_comparable_executions(conn, total_documentos=total_documentos)
    return [ComparacionOut(**r) for r in rows]


@router.get("/ejecuciones/{ejecucion_id}/exportar")
def export_ejecucion_csv(ejecucion_id: str) -> StreamingResponse:
    with _db_conn() as conn:
        detail = get_execution_detail(conn, ejecucion_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Ejecución '{ejecucion_id}' no encontrada")

    m = detail.get("metricas") or {}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "tipo",
            "estado",
            "total_documentos",
            "workers",
            "inicio",
            "fin",
            "duracion_segundos",
            "procesados",
            "validos",
            "invalidos",
            "fallidos",
            "throughput",
            "speedup",
            "eficiencia",
        ]
    )
    writer.writerow(
        [
            detail["id"],
            detail["tipo"],
            detail["estado"],
            detail["total_documentos"],
            detail["workers"],
            detail["inicio"].isoformat() if detail["inicio"] else "",
            detail["fin"].isoformat() if detail["fin"] else "",
            detail["duracion_segundos"] if detail["duracion_segundos"] is not None else "",
            m.get("procesados", ""),
            m.get("validos", ""),
            m.get("invalidos", ""),
            m.get("fallidos", ""),
            m.get("throughput", ""),
            m.get("speedup", ""),
            m.get("eficiencia", ""),
        ]
    )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="ejecucion_{ejecucion_id}.csv"'},
    )


@router.get("/infraestructura/estado", response_model=InfraestructuraEstadoOut)
def get_infraestructura_estado() -> InfraestructuraEstadoOut:
    db_status = "disconnected"
    activas = 0
    pendientes = 0
    fallidas = 0
    try:
        with _db_conn() as conn:
            db_status = "connected"
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT status, COUNT(*)
                    FROM tasks
                    GROUP BY status
                    """
                )
                for status, count in cur.fetchall():
                    if status == "processing":
                        activas = int(count)
                    elif status == "pending":
                        pendientes = int(count)
                    elif status == "failed":
                        fallidas = int(count)
    except Exception:
        db_status = "error"

    rmq_host = os.getenv("RABBITMQ_HOST", "localhost")
    rmq_port = int(os.getenv("RABBITMQ_PORT", "5672"))
    rmq_status = "unreachable"
    try:
        with socket.create_connection((rmq_host, rmq_port), timeout=2):
            rmq_status = "reachable"
    except OSError:
        rmq_status = "unreachable"

    return InfraestructuraEstadoOut(
        api="ok",
        database=db_status,
        rabbitmq=rmq_status,
        tareas_activas=activas,
        tareas_pendientes=pendientes,
        tareas_fallidas=fallidas,
        ultima_actualizacion=datetime.now(timezone.utc),
    )
