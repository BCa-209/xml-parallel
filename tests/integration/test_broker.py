"""Integration tests for RabbitMQ publisher, consumer, ACK, redelivery, and DLQ."""

from __future__ import annotations

import json
import threading
import time
import uuid

import pika
import pytest
from pika.exceptions import AMQPConnectionError

from master.broker import RabbitMQConfig, declare_queues
from master.publisher import RabbitMQPublisher
from worker.consumer import RabbitMQConsumer


def _unique_config(max_retries: int = 3) -> RabbitMQConfig:
    suffix = uuid.uuid4().hex[:8]
    base = RabbitMQConfig.from_env()
    return RabbitMQConfig(
        host=base.host,
        port=base.port,
        user=base.user,
        password=base.password,
        queue_name=f"test_xml_tasks_{suffix}",
        dlq_name=f"test_xml_tasks_dlq_{suffix}",
        prefetch_count=1,
        max_retries=max_retries,
    )


@pytest.fixture(scope="module")
def check_rabbitmq():
    cfg = RabbitMQConfig.from_env()
    try:
        conn = pika.BlockingConnection(cfg.connection_parameters())
        conn.close()
    except AMQPConnectionError as exc:
        pytest.skip(f"RabbitMQ not available at {cfg.host}:{cfg.port}: {exc}")


def _cleanup_queues(cfg: RabbitMQConfig) -> None:
    conn = pika.BlockingConnection(cfg.connection_parameters())
    ch = conn.channel()
    ch.queue_delete(queue=cfg.queue_name)
    ch.queue_delete(queue=cfg.dlq_name)
    conn.close()


def test_multiple_workers_consume_all_messages_with_ack(check_rabbitmq) -> None:
    cfg = _unique_config()
    received: list[str] = []
    lock = threading.Lock()
    done_event = threading.Event()

    def handler(payload: dict) -> None:
        with lock:
            received.append(payload["task_id"])
            if len(received) == 10:
                done_event.set()

    with RabbitMQPublisher(cfg) as pub:
        pub.publish_batch(
            [{"task_id": f"task-{i}", "document_id": f"COMP-{i:06d}"} for i in range(10)]
        )

    c1 = RabbitMQConsumer(handler=handler, config=cfg)
    c2 = RabbitMQConsumer(handler=handler, config=cfg)
    t1 = threading.Thread(target=c1.consume_forever, kwargs={"reconnect_delay": 0.2}, daemon=True)
    t2 = threading.Thread(target=c2.consume_forever, kwargs={"reconnect_delay": 0.2}, daemon=True)
    t1.start()
    t2.start()

    try:
        assert done_event.wait(timeout=10.0), f"Only received {len(received)}/10 messages"
        assert sorted(received) == [f"task-{i}" for i in range(10)]
    finally:
        c1.stop()
        c2.stop()
        t1.join(timeout=3.0)
        t2.join(timeout=3.0)
        _cleanup_queues(cfg)


def test_unacked_message_is_redelivered(check_rabbitmq) -> None:
    cfg = _unique_config()
    with RabbitMQPublisher(cfg) as pub:
        pub.publish_task({"task_id": "unacked-1", "document_id": "COMP-000099"})

    # Consumer 1 pulls the message without sending ACK and closes connection.
    conn1 = pika.BlockingConnection(cfg.connection_parameters())
    ch1 = conn1.channel()
    declare_queues(ch1, cfg)
    method, _, body = ch1.basic_get(queue=cfg.queue_name, auto_ack=False)
    assert method is not None
    assert json.loads(body.decode("utf-8"))["task_id"] == "unacked-1"
    conn1.close()

    # Consumer 2 must receive the redelivered message.
    conn2 = pika.BlockingConnection(cfg.connection_parameters())
    ch2 = conn2.channel()
    method2, _, body2 = ch2.basic_get(queue=cfg.queue_name, auto_ack=False)
    try:
        assert method2 is not None
        assert json.loads(body2.decode("utf-8"))["task_id"] == "unacked-1"
        ch2.basic_ack(delivery_tag=method2.delivery_tag)
    finally:
        conn2.close()
        _cleanup_queues(cfg)


def test_retries_and_dlq_routing(check_rabbitmq) -> None:
    cfg = _unique_config(max_retries=2)
    attempts = 0
    dlq_ready = threading.Event()

    def failing_handler(payload: dict) -> None:
        nonlocal attempts
        attempts += 1
        if attempts >= 2:
            # Give a brief moment after return for DLQ publish to happen
            threading.Timer(0.2, dlq_ready.set).start()
        raise RuntimeError("simulated processing failure")

    with RabbitMQPublisher(cfg) as pub:
        pub.publish_task({"task_id": "fail-1", "document_id": "COMP-000777"})

    consumer = RabbitMQConsumer(handler=failing_handler, config=cfg)
    t = threading.Thread(target=consumer.consume_forever, kwargs={"reconnect_delay": 0.2}, daemon=True)
    t.start()

    try:
        assert dlq_ready.wait(timeout=10.0)
        time.sleep(0.2)
    finally:
        consumer.stop()
        t.join(timeout=3.0)

    conn = pika.BlockingConnection(cfg.connection_parameters())
    ch = conn.channel()
    try:
        method, props, body = ch.basic_get(queue=cfg.dlq_name, auto_ack=True)
        assert method is not None
        assert json.loads(body.decode("utf-8"))["task_id"] == "fail-1"
        assert props.headers["x-error-reason"] == "simulated processing failure"
    finally:
        conn.close()
        _cleanup_queues(cfg)
