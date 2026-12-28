"""Import benchmark_raw.csv runs into PostgreSQL ejecuciones and metricas_ejecucion."""

from __future__ import annotations

import csv
from pathlib import Path

from persistence.database import DatabaseConfig, apply_migrations, get_connection
from persistence.repositories import record_execution_and_metrics


def import_csv_to_db(csv_path: Path = Path("benchmarks/results/benchmark_raw.csv")) -> int:
    if not csv_path.is_file():
        raise FileNotFoundError(f"Benchmark CSV not found: {csv_path}")

    with csv_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    with get_connection(DatabaseConfig.from_env()) as conn:
        apply_migrations(conn)
        for row in rows:
            workers = int(row["worker_replicas"])
            tipo = "secuencial" if workers == 0 else "distribuida"
            failures = int(row["failure_count"])
            estado = "fallida" if failures > 0 else "completada"
            record_execution_and_metrics(
                conn=conn,
                ejecucion_id=row["run_id"],
                tipo=tipo,
                estado=estado,
                total_documentos=int(row["dataset_size"]),
                workers=workers,
                duracion_segundos=float(row["elapsed_seconds"]),
                procesados=int(row["processed_documents"]),
                validos=int(row["valid_documents"]),
                invalidos=int(row["invalid_documents"]),
                fallidos=failures,
                throughput=float(row["throughput"]),
                speedup=float(row["speedup"]),
                eficiencia=float(row["efficiency"]),
                version_codigo="benchmark-fase9",
                configuracion={"repetition": int(row["repetition"]), "source": "benchmark_raw.csv"},
            )
    return len(rows)


if __name__ == "__main__":
    count = import_csv_to_db()
    print(f"Importadas {count} ejecuciones a PostgreSQL.")
