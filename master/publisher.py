"""RabbitMQ task publisher for the Master component."""

from __future__ import annotations

import json
import logging
from typing import Iterable

import pika

from master.broker import RabbitMQConfig, declare_queues

logger = logging.getLogger(__name__)


class RabbitMQPublisher:
    """Publishes persistent task messages to a durable RabbitMQ queue."""

    def __init__(self, config: RabbitMQConfig | None = None) -> None:
        self.config = config or RabbitMQConfig.from_env()
        self._connection: pika.BlockingConnection | None = None
        self._channel: pika.adapters.blocking_connection.BlockingChannel | None = None

    def connect(self) -> None:
        """Open connection, declare durable queues, and enable publisher confirms."""
        if self._connection and self._connection.is_open:
            return
        self._connection = pika.BlockingConnection(self.config.connection_parameters())
        self._channel = self._connection.channel()
        declare_queues(self._channel, self.config)
        self._channel.confirm_delivery()
        logger.info(
            "Publisher connected to RabbitMQ at %s:%s (queue=%s)",
            self.config.host,
            self.config.port,
            self.config.queue_name,
        )

    def publish_task(self, payload: dict) -> None:
        """Publish a single persistent JSON task message."""
        if self._channel is None or not self._channel.is_open:
            self.connect()
        assert self._channel is not None
        body = json.dumps(payload).encode("utf-8")
        properties = pika.BasicProperties(
            delivery_mode=2,
            content_type="application/json",
            headers={"x-retry-count": 0},
        )
        self._channel.basic_publish(
            exchange="",
            routing_key=self.config.queue_name,
            body=body,
            properties=properties,
            mandatory=True,
        )

    def publish_batch(self, payloads: Iterable[dict]) -> int:
        """Publish multiple task messages and return count published."""
        count = 0
        for payload in payloads:
            self.publish_task(payload)
            count += 1
        return count

    def close(self) -> None:
        """Close the RabbitMQ connection cleanly."""
        if self._connection and self._connection.is_open:
            self._connection.close()
        self._connection = None
        self._channel = None

    def __enter__(self) -> RabbitMQPublisher:
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
