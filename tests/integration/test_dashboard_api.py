"""Acceptance tests PA-01..PA-10 for FastAPI dashboard backend and API client."""

from __future__ import annotations

import csv
import io
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from dashboard.services.api_client import ApiUnavailableError, DashboardApiClient
from persistence.database import DatabaseConfig, apply_migrations, get_connection
from persistence.repositories import record_execution_and_metrics


@pytest.fixture(scope="module")
def api_client():
    cfg = DatabaseConfig.from_env()
    try:
        conn = get_connection(cfg)
    except psycopg.OperationalError as exc:
        pytest.skip(f"PostgreSQL not available: {exc}")

    apply_migrations(conn)
    conn.close()
    return TestClient(app)


@pytest.fixture(scope="module")
def seeded_runs(api_client):
    suffix = uuid.uuid4().hex[:8]
    seq_id = f"pa-seq-{suffix}"
    p2_id = f"pa-dist-p2-{suffix}"
    fail_id = f"pa-fail-{suffix}"
    noor_seq_id = f"pa-noseq-{suffix}"

    with get_connection(DatabaseConfig.from_env()) as conn:
        # Sequential baseline for 2000 docs (10s -> 200 docs/s)
        record_execution_and_metrics(
            conn,
            ejecucion_id=seq_id,
            tipo="secuencial",
            estado="completada",
            total_documentos=2000,
            workers=0,
            duracion_segundos=10.0,
            procesados=2000,
            validos=1600,
            invalidos=400,
            fallidos=0,
            throughput=200.0,
            speedup=1.0,
            eficiencia=100.0,
            configuracion={"seed": 42},
        )
        # Distributed P=2 for 2000 docs (5s -> 400 docs/s, speedup=2.0, eff=100%)
        record_execution_and_metrics(
            conn,
            ejecucion_id=p2_id,
            tipo="distribuida",
            estado="completada",
            total_documentos=2000,
            workers=2,
            duracion_segundos=5.0,
            procesados=2000,
            validos=1600,
            invalidos=400,
            fallidos=0,
            throughput=400.0,
            speedup=2.0,
            eficiencia=100.0,
            configuracion={"seed": 42},
        )
        # Failed run for 2000 docs (must NOT appear in comparable benchmarks - PA-10)
        record_execution_and_metrics(
            conn,
            ejecucion_id=fail_id,
            tipo="distribuida",
            estado="fallida",
            total_documentos=2000,
            workers=4,
            duracion_segundos=1.0,
            procesados=500,
            validos=400,
            invalidos=100,
            fallidos=1500,
            throughput=500.0,
        )
        # Distributed run for 3333 docs with NO sequential baseline (RF-11: speedup/eff must be None, not 0)
        record_execution_and_metrics(
            conn,
            ejecucion_id=noor_seq_id,
            tipo="distribuida",
            estado="completada",
            total_documentos=3333,
            workers=4,
            duracion_segundos=3.0,
            procesados=3333,
            validos=3000,
            invalidos=333,
            fallidos=0,
            throughput=1111.0,
        )
    return {"seq_id": seq_id, "p2_id": p2_id, "fail_id": fail_id, "noseq_id": noor_seq_id}


def test_pa01_pa02_history_detail_and_404(api_client: TestClient, seeded_runs: dict) -> None:
    resp = api_client.get("/api/ejecuciones")
    assert resp.status_code == 200
    ids = {r["id"] for r in resp.json()}
    assert seeded_runs["seq_id"] in ids
    assert seeded_runs["p2_id"] in ids

    detail = api_client.get(f"/api/ejecuciones/{seeded_runs['p2_id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["workers"] == 2
    assert body["metricas"]["procesados"] == 2000

    missing = api_client.get("/api/ejecuciones/non-existent-id-xyz")
    assert missing.status_code == 404


def test_pa03_pa04_pa05_pa06_pa10_comparisons_and_metrics(
    api_client: TestClient, seeded_runs: dict
) -> None:
    resp = api_client.get("/api/comparaciones", params={"total_documentos": 2000})
    assert resp.status_code == 200
    rows = resp.json()
    ids = {r["id"] for r in rows}

    # PA-10: failed execution must not appear as successful benchmark
    assert seeded_runs["fail_id"] not in ids
    assert seeded_runs["seq_id"] in ids
    assert seeded_runs["p2_id"] in ids

    p2_row = next(r for r in rows if r["id"] == seeded_runs["p2_id"])
    assert p2_row["throughput"] == 400.0
    assert p2_row["speedup"] == 2.0
    assert p2_row["eficiencia"] == 100.0

    # RF-11: missing sequential baseline -> speedup & eficiencia must be None, never 0
    resp_noseq = api_client.get("/api/comparaciones", params={"total_documentos": 3333})
    assert resp_noseq.status_code == 200
    noseq_row = next(r for r in resp_noseq.json() if r["id"] == seeded_runs["noseq_id"])
    assert noseq_row["speedup"] is None
    assert noseq_row["eficiencia"] is None


def test_pa07_pa08_filters_and_csv_export(api_client: TestClient, seeded_runs: dict) -> None:
    filtered = api_client.get(
        "/api/ejecuciones",
        params={"tipo": "distribuida", "estado": "fallida", "workers": 4},
    )
    assert filtered.status_code == 200
    assert any(r["id"] == seeded_runs["fail_id"] for r in filtered.json())

    csv_resp = api_client.get(f"/api/ejecuciones/{seeded_runs['p2_id']}/exportar")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    rows = list(csv.DictReader(io.StringIO(csv_resp.text)))
    assert len(rows) == 1
    assert rows[0]["id"] == seeded_runs["p2_id"]
    assert rows[0]["procesados"] == "2000"


def test_pa09_api_unavailable_raises_clean_error() -> None:
    client = DashboardApiClient(base_url="http://127.0.0.1:59999", timeout=0.5)
    with pytest.raises(ApiUnavailableError):
        client.list_ejecuciones()
