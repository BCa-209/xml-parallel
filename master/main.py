"""CLI entrypoint for the Master coordinator."""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

from master.aggregator import consolidate_run
from master.broker import RabbitMQConfig
from master.dispatcher import dispatch_batch, wait_for_run_completion
from persistence.database import DatabaseConfig, apply_migrations, get_connection


def run_master(
    input_dir: Path,
    output_path: Path | None = None,
    run_id: str | None = None,
    poll_interval: float = 0.25,
    timeout_seconds: float = 300.0,
    db_config: DatabaseConfig | None = None,
    rmq_config: RabbitMQConfig | None = None,
) -> dict:
    """Execute full Master workflow: migrate, dispatch, wait, and consolidate."""
    with get_connection(db_config) as conn:
        apply_migrations(conn)
        start = time.perf_counter()
        actual_run_id = dispatch_batch(
            conn=conn,
            input_dir=input_dir,
            run_id=run_id,
            rmq_config=rmq_config,
        )
        wait_for_run_completion(
            conn=conn,
            run_id=actual_run_id,
            poll_interval=poll_interval,
            timeout_seconds=timeout_seconds,
        )
        elapsed = time.perf_counter() - start
        return consolidate_run(
            conn=conn,
            run_id=actual_run_id,
            elapsed_seconds=elapsed,
            input_dir=str(input_dir),
            output_path=output_path,
        )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Coordinador Master para procesamiento distribuido de XML."
    )
    parser.add_argument("--input", type=Path, required=True, help="Directorio del lote XML.")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Ruta del archivo JSON consolidado (por defecto: <input>/distributed_results.json).",
    )
    parser.add_argument("--run-id", type=str, default=None, help="Identificador de ejecución.")
    parser.add_argument("--poll-interval", type=float, default=0.25, help="Intervalo de sondeo (s).")
    parser.add_argument("--timeout", type=float, default=300.0, help="Tiempo máximo de espera (s).")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    args = parse_args(argv)
    output_path = args.output or (args.input / "distributed_results.json")
    summary = run_master(
        input_dir=args.input,
        output_path=output_path,
        run_id=args.run_id,
        poll_interval=args.poll_interval,
        timeout_seconds=args.timeout,
    )
    print(
        f"Master completado (run_id={summary['run_id']}): "
        f"processed={summary['processed_documents']}, "
        f"valid={summary['valid_documents']}, invalid={summary['invalid_documents']}, "
        f"failed={summary['failed_tasks']}, "
        f"elapsed={summary['elapsed_seconds']:.4f}s, "
        f"throughput={summary['throughput_docs_per_sec']:.2f} docs/s"
    )
    print(f"Resultados consolidados en '{output_path}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
