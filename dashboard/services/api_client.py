"""HTTP client for the FastAPI dashboard backend."""

from __future__ import annotations

import os
from typing import Any

import httpx


class ApiUnavailableError(Exception):
    """Raised when the FastAPI backend is unreachable or returns an unexpected error."""


class DashboardApiClient:
    """Thin HTTP/JSON client reading API_BASE_URL from environment."""

    def __init__(self, base_url: str | None = None, timeout: float = 5.0) -> None:
        self.base_url = (base_url or os.getenv("API_BASE_URL", "http://localhost:8000")).rstrip("/")
        self.timeout = timeout

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        try:
            resp = httpx.get(url, params=params, timeout=self.timeout)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as exc:
            raise ApiUnavailableError(f"No se pudo conectar con la API ({url}): {exc}") from exc

    def get_health(self) -> dict[str, Any]:
        return self._get("/api/health")

    def list_ejecuciones(
        self,
        tipo: str | None = None,
        total_documentos: int | None = None,
        workers: int | None = None,
        estado: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}
        if tipo:
            params["tipo"] = tipo
        if total_documentos is not None:
            params["total_documentos"] = total_documentos
        if workers is not None:
            params["workers"] = workers
        if estado:
            params["estado"] = estado
        return self._get("/api/ejecuciones", params=params)

    def get_ejecucion(self, ejecucion_id: str) -> dict[str, Any]:
        return self._get(f"/api/ejecuciones/{ejecucion_id}")

    def get_comparaciones(self, total_documentos: int | None = None) -> list[dict[str, Any]]:
        params = {"total_documentos": total_documentos} if total_documentos is not None else None
        return self._get("/api/comparaciones", params=params)

    def get_infraestructura_estado(self) -> dict[str, Any]:
        return self._get("/api/infraestructura/estado")

    def export_ejecucion_csv(self, ejecucion_id: str) -> bytes:
        url = f"{self.base_url}/api/ejecuciones/{ejecucion_id}/exportar"
        try:
            resp = httpx.get(url, timeout=self.timeout)
            resp.raise_for_status()
            return resp.content
        except httpx.HTTPError as exc:
            raise ApiUnavailableError(f"Error al exportar CSV ({url}): {exc}") from exc
