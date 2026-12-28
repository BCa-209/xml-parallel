"""RabbitMQ configuration and queue topology helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass

import pika


@dataclass(frozen=True)
class RabbitMQConfig:
    """RabbitMQ connection and queue settings loaded from environment variables."""

    host: str = "localhost"
    port: int = 5672
    user: str = "guest"
    password: str = "guest"
    queue_name: str = "xml_tasks"
    dlq_name: str = "xml_tasks_dlq"
    prefetch_count: int = 1
    max_retries: int = 3

    @classmethod
    def from_env(cls) -> RabbitMQConfig:
        """Build configuration from RABBITMQ_* and WORKER_* environment variables."""
        return cls(
            host=os.getenv("RABBITMQ_HOST", "localhost"),
            port=int(os.getenv("RABBITMQ_PORT", "5672")),
            user=os.getenv("RABBITMQ_USER", "guest"),
            password=os.getenv("RABBITMQ_PASSWORD", "guest"),
            queue_name=os.getenv("RABBITMQ_QUEUE", "xml_tasks"),
            dlq_name=os.getenv("RABBITMQ_DLQ", "xml_tasks_dlq"),
            prefetch_count=int(os.getenv("WORKER_PREFETCH_COUNT", "1")),
            max_retries=int(os.getenv("MAX_RETRIES", "3")),
        )

    def connection_parameters(self) -> pika.ConnectionParameters:
        """Return pika ConnectionParameters for BlockingConnection."""
        credentials = pika.PlainCredentials(self.user, self.password)
        return pika.ConnectionParameters(
            host=self.host,
            port=self.port,
            credentials=credentials,
            heartbeat=60,
            blocked_connection_timeout=30,
        )


def declare_queues(channel: pika.adapters.blocking_connection.BlockingChannel, config: RabbitMQConfig) -> None:
    """Declare durable main task queue and durable DLQ."""
    channel.queue_declare(queue=config.queue_name, durable=True)
    channel.queue_declare(queue=config.dlq_name, durable=True)
