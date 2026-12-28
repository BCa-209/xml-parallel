"""End-to-end integration tests for Master-Worker with 1, 2, and 4 Workers."""

from __future__ import annotations

import threading
import uuid
from pathlib import Path

import pika
import psycopg
import pytest
from pika.exceptions import AMQPConnectionError

from generator.generate import generate_batch
from master.broker import RabbitMQConfig
from master.main import run_master
from persistence.database import DatabaseConfig, get_connection
from sequential.main import run_sequential
from worker.consumer import RabbitMQConsumer
from worker.processor import WorkerTaskProcessor


@pytest.fixture(scope="module")
def services_ready():
    db_cfg = DatabaseConfig.from_env()
    rmq_cfg = RabbitMQConfig.from_env()
    try:
        with get_connection(db_cfg):
            pass
    except psycopg.OperationalError as exc:
        pytest.skip(f"PostgreSQL not available: {exc}")

    try:
        conn = pika.BlockingConnection(rmq_cfg.connection_parameters())
        conn.close()
    except AMQPConnectionError as exc:
        pytest.skip(f"RabbitMQ not available: {exc}")


@pytest.mark.parametrize("num_workers", [1, 2, 4])
def test_master_worker_matches_sequential_for_p_workers(
    tmp_path: Path,
    services_ready,
    num_workers: int,
) -> None:
    batch_dir = tmp_path / f"batch_p{num_workers}"
    generate_batch(output_dir=batch_dir, count=100, seed=42, invalid_ratio=0.20)
    seq_summary = run_sequential(input_dir=batch_dir)

    suffix = uuid.uuid4().hex[:8]
    base_rmq = RabbitMQConfig.from_env()
    rmq_cfg = RabbitMQConfig(
        host=base_rmq.host,
        port=base_rmq.port,
        user=base_rmq.user,
        password=base_rmq.password,
        queue_name=f"test_mw_tasks_{suffix}",
        dlq_name=f"test_mw_dlq_{suffix}",
        prefetch_count=1,
        max_retries=3,
    )
    db_cfg = DatabaseConfig.from_env()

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
        dist_summary = run_master(
            input_dir=batch_dir,
            output_path=batch_dir / "distributed_results.json",
            run_id=f"run-mw-p{num_workers}-{suffix}",
            poll_interval=0.1,
            timeout_seconds=30.0,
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

    assert dist_summary["processed_documents"] == seq_summary["processed_documents"] == 100
    assert dist_summary["failed_tasks"] == 0
    assert dist_summary["valid_documents"] == seq_summary["valid_documents"]
    assert dist_summary["invalid_documents"] == seq_summary["invalid_documents"]
    assert dist_summary["duplicate_document_ids"] == seq_summary["duplicate_document_ids"]
    assert dist_summary["results"] == seq_summary["results"]
