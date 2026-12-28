"""Reproducible benchmark runner comparing sequential vs P in {1, 2, 4} Workers."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import threading
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

import pika

from generator.generate import generate_batch
from master.broker import RabbitMQConfig
from master.main import run_master
from persistence.database import DatabaseConfig
from sequential.main import run_sequential
from worker.consumer import RabbitMQConsumer
from worker.processor import WorkerTaskProcessor


@dataclass
class BenchmarkRow:
    run_id: str
    dataset_size: int
    worker_replicas: int
    repetition: int
    elapsed_seconds: float
    processed_documents: int
    valid_documents: int
    invalid_documents: int
    throughput: float
    speedup: float
    efficiency: float
    retry_count: int
    failure_count: int


def _run_distributed_once(
    batch_dir: Path,
    num_workers: int,
    run_id: str,
    db_cfg: DatabaseConfig,
    base_rmq: RabbitMQConfig,
) -> dict:
    suffix = uuid.uuid4().hex[:8]
    rmq_cfg = RabbitMQConfig(
        host=base_rmq.host,
        port=base_rmq.port,
        user=base_rmq.user,
        password=base_rmq.password,
        queue_name=f"bench_tasks_{suffix}",
        dlq_name=f"bench_dlq_{suffix}",
        prefetch_count=1,
        max_retries=3,
    )

    processors: list[WorkerTaskProcessor] = []
    consumers: list[RabbitMQConsumer] = []
    threads: list[threading.Thread] = []

    for _ in range(num_workers):
        proc = WorkerTaskProcessor(db_config=db_cfg, max_retries=rmq_cfg.max_retries)
        cons = RabbitMQConsumer(handler=proc.handle_message, config=rmq_cfg)
        t = threading.Thread(
            target=cons.consume_forever,
            kwargs={"reconnect_delay": 0.2},
            daemon=True,
        )
        processors.append(proc)
        consumers.append(cons)
        threads.append(t)
        t.start()

    try:
        return run_master(
            input_dir=batch_dir,
            output_path=None,
            run_id=run_id,
            poll_interval=0.05,
            timeout_seconds=600.0,
            db_config=db_cfg,
            rmq_config=rmq_cfg,
        )
    finally:
        for cons in consumers:
            cons.stop()
        for t in threads:
            t.join(timeout=3.0)
        for proc in processors:
            proc.close()

        conn = pika.BlockingConnection(rmq_cfg.connection_parameters())
        ch = conn.channel()
        ch.queue_delete(queue=rmq_cfg.queue_name)
        ch.queue_delete(queue=rmq_cfg.dlq_name)
        conn.close()


def run_benchmarks(
    sizes: list[int],
    workers_list: list[int],
    repetitions: int,
    seed: int,
    output_dir: Path,
) -> list[BenchmarkRow]:
    db_cfg = DatabaseConfig.from_env()
    rmq_cfg = RabbitMQConfig.from_env()

    # Warmup run (excluded from recorded metrics)
    warmup_dir = Path("data") / "bench_warmup"
    generate_batch(output_dir=warmup_dir, count=50, seed=seed, invalid_ratio=0.20)
    run_sequential(input_dir=warmup_dir)
    _run_distributed_once(warmup_dir, num_workers=1, run_id=f"warmup-{uuid.uuid4().hex[:6]}", db_cfg=db_cfg, base_rmq=rmq_cfg)

    rows: list[BenchmarkRow] = []
    for size in sizes:
        batch_dir = Path("data") / f"bench_{size}_seed_{seed}"
        if not (batch_dir / "xml").is_dir() or len(list((batch_dir / "xml").glob("*.xml"))) != size:
            generate_batch(output_dir=batch_dir, count=size, seed=seed, invalid_ratio=0.20)

        seq_times: list[float] = []
        for rep in range(1, repetitions + 1):
            res = run_sequential(input_dir=batch_dir)
            seq_times.append(res["elapsed_seconds"])
            rows.append(
                BenchmarkRow(
                    run_id=f"seq-{size}-r{rep}",
                    dataset_size=size,
                    worker_replicas=0,
                    repetition=rep,
                    elapsed_seconds=res["elapsed_seconds"],
                    processed_documents=res["processed_documents"],
                    valid_documents=res["valid_documents"],
                    invalid_documents=res["invalid_documents"],
                    throughput=res["throughput_docs_per_sec"],
                    speedup=1.0,
                    efficiency=100.0,
                    retry_count=0,
                    failure_count=0,
                )
            )
        mean_seq = statistics.mean(seq_times)

        for p in workers_list:
            for rep in range(1, repetitions + 1):
                run_id = f"dist-{size}-p{p}-r{rep}-{uuid.uuid4().hex[:6]}"
                res = _run_distributed_once(
                    batch_dir=batch_dir,
                    num_workers=p,
                    run_id=run_id,
                    db_cfg=db_cfg,
                    base_rmq=rmq_cfg,
                )
                elapsed = res["elapsed_seconds"]
                speedup = mean_seq / elapsed if elapsed > 0 else 0.0
                efficiency = (speedup / p) * 100.0 if p > 0 else 0.0
                rows.append(
                    BenchmarkRow(
                        run_id=run_id,
                        dataset_size=size,
                        worker_replicas=p,
                        repetition=rep,
                        elapsed_seconds=elapsed,
                        processed_documents=res["processed_documents"],
                        valid_documents=res["valid_documents"],
                        invalid_documents=res["invalid_documents"],
                        throughput=res["throughput_docs_per_sec"],
                        speedup=round(speedup, 4),
                        efficiency=round(efficiency, 2),
                        retry_count=0,
                        failure_count=res["failed_tasks"],
                    )
                )

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "benchmark_raw.csv"
    fieldnames = list(BenchmarkRow.__dataclass_fields__.keys())
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(asdict(r))

    json_path = output_dir / "benchmark_raw.json"
    json_path.write_text(json.dumps([asdict(r) for r in rows], indent=2), encoding="utf-8")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Ejecutar matriz de benchmarks.")
    parser.add_argument("--sizes", type=int, nargs="+", default=[500, 1000])
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4])
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, default=Path("benchmarks/results"))
    args = parser.parse_args()

    rows = run_benchmarks(
        sizes=args.sizes,
        workers_list=args.workers,
        repetitions=args.repetitions,
        seed=args.seed,
        output_dir=args.output_dir,
    )
    print(f"Benchmarks completados: {len(rows)} ejecuciones guardadas en '{args.output_dir}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
