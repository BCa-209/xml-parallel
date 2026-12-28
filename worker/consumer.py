"""RabbitMQ consumer with manual ACK, bounded retries, DLQ, and reconnection."""

from __future__ import annotations

import json
import logging
import time
from typing import Callable

import pika
from pika.exceptions import AMQPConnectionError, StreamLostError

from master.broker import RabbitMQConfig, declare_queues

logger = logging.getLogger(__name__)


class PermanentTaskError(Exception):
    """Raised when a task cannot succeed on retry and should go directly to DLQ."""


class RabbitMQConsumer:
    """Consumes task messages from RabbitMQ with manual ACK and DLQ routing."""

    def __init__(
        self,
        handler: Callable[[dict], None],
        config: RabbitMQConfig | None = None,
    ) -> None:
        self.handler = handler
        self.config = config or RabbitMQConfig.from_env()
        self._connection: pika.BlockingConnection | None = None
        self._channel: pika.adapters.blocking_connection.BlockingChannel | None = None
        self._stopping = False

    def connect(self) -> None:
        """Connect to RabbitMQ, declare queues, and set prefetch QoS."""
        self._connection = pika.BlockingConnection(self.config.connection_parameters())
        self._channel = self._connection.channel()
        declare_queues(self._channel, self.config)
        self._channel.basic_qos(prefetch_count=self.config.prefetch_count)
        logger.info(
            "Worker connected to RabbitMQ at %s:%s (queue=%s, prefetch=%s)",
            self.config.host,
            self.config.port,
            self.config.queue_name,
            self.config.prefetch_count,
        )

    def _send_to_dlq(
        self,
        channel: pika.adapters.blocking_connection.BlockingChannel,
        body: bytes,
        headers: dict,
        error_reason: str,
    ) -> None:
        dlq_headers = dict(headers)
        dlq_headers["x-error-reason"] = error_reason[:500]
        channel.basic_publish(
            exchange="",
            routing_key=self.config.dlq_name,
            body=body,
            properties=pika.BasicProperties(
                delivery_mode=2,
                content_type="application/json",
                headers=dlq_headers,
            ),
        )

    def _republish_for_retry(
        self,
        channel: pika.adapters.blocking_connection.BlockingChannel,
        body: bytes,
        headers: dict,
        next_retry: int,
    ) -> None:
        retry_headers = dict(headers)
        retry_headers["x-retry-count"] = next_retry
        channel.basic_publish(
            exchange="",
            routing_key=self.config.queue_name,
            body=body,
            properties=pika.BasicProperties(
                delivery_mode=2,
                content_type="application/json",
                headers=retry_headers,
            ),
        )

    def _on_message(self, channel, method, properties, body: bytes) -> None:
        headers = dict(properties.headers or {}) if properties and properties.headers else {}
        retry_count = int(headers.get("x-retry-count", 0))

        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            logger.error("Malformed JSON message routed to DLQ: %s", exc)
            self._send_to_dlq(channel, body, headers, f"invalid_json: {exc}")
            channel.basic_ack(delivery_tag=method.delivery_tag)
            return

        try:
            self.handler(payload)
        except PermanentTaskError as exc:
            logger.warning("Permanent task error routed to DLQ: %s", exc)
            self._send_to_dlq(channel, body, headers, str(exc))
            channel.basic_ack(delivery_tag=method.delivery_tag)
        except Exception as exc:
            next_retry = retry_count + 1
            if next_retry >= self.config.max_retries:
                logger.error(
                    "Max retries (%s) reached for task; routing to DLQ: %s",
                    self.config.max_retries,
                    exc,
                )
                self._send_to_dlq(channel, body, headers, str(exc))
            else:
                logger.warning(
                    "Task failed (attempt %s/%s), requeueing: %s",
                    next_retry,
                    self.config.max_retries,
                    exc,
                )
                self._republish_for_retry(channel, body, headers, next_retry)
            channel.basic_ack(delivery_tag=method.delivery_tag)
        else:
            channel.basic_ack(delivery_tag=method.delivery_tag)

    def consume_forever(self, reconnect_delay: float = 2.0) -> None:
        """Start consuming messages with automatic reconnection on broker drop."""
        self._stopping = False
        while not self._stopping:
            try:
                self.connect()
                assert self._channel is not None
                self._channel.basic_consume(
                    queue=self.config.queue_name,
                    on_message_callback=self._on_message,
                    auto_ack=False,
                )
                self._channel.start_consuming()
            except (AMQPConnectionError, StreamLostError) as exc:
                if self._stopping:
                    break
                logger.warning(
                    "RabbitMQ connection lost (%s); reconnecting in %.1fs",
                    exc,
                    reconnect_delay,
                )
                time.sleep(reconnect_delay)
            finally:
                self.close_connection_only()

    def stop(self) -> None:
        """Signal the consumer loop to stop."""
        self._stopping = True
        if self._connection and self._connection.is_open:
            try:
                self._connection.add_callback_threadsafe(self._stop_channel)
            except Exception:
                pass

    def _stop_channel(self) -> None:
        if self._channel and self._channel.is_open:
            self._channel.stop_consuming()

    def close_connection_only(self) -> None:
        """Close underlying AMQP connection if still open."""
        if self._connection and self._connection.is_open:
            try:
                self._connection.close()
            except Exception:
                pass
        self._connection = None
        self._channel = None
