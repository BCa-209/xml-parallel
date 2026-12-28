"""FastAPI entrypoint for xml-parallel results and metrics API."""

from __future__ import annotations

from fastapi import FastAPI

from backend.app.api.ejecuciones import router as ejecuciones_router

app = FastAPI(
    title="XML-PARALLEL Results API",
    version="1.0.0",
    description="API de consulta de ejecuciones, métricas de rendimiento y estado operativo.",
)

app.include_router(ejecuciones_router)
