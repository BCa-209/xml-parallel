"""Pydantic response schemas for the dashboard API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class MetricasOut(BaseModel):
    procesados: int
    validos: int
    invalidos: int
    fallidos: int
    throughput: float | None = None
    speedup: float | None = None
    eficiencia: float | None = None


class EjecucionSummaryOut(BaseModel):
    id: str
    tipo: str
    estado: str
    total_documentos: int
    workers: int
    inicio: datetime
    fin: datetime | None = None
    duracion_segundos: float | None = None
    version_codigo: str | None = None
    configuracion: dict[str, Any] = {}
    metricas: MetricasOut | None = None


class ComparacionOut(BaseModel):
    id: str
    tipo: str
    total_documentos: int
    workers: int
    duracion_segundos: float
    procesados: int
    validos: int
    invalidos: int
    throughput: float | None = None
    speedup: float | None = None
    eficiencia: float | None = None


class InfraestructuraEstadoOut(BaseModel):
    api: str
    database: str
    rabbitmq: str
    tareas_activas: int
    tareas_pendientes: int
    tareas_fallidas: int
    ultima_actualizacion: datetime
