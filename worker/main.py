"""CLI entrypoint for the Worker service."""

from __future__ import annotations

import logging
import signal

from master.broker import RabbitMQConfig
from persistence.database import DatabaseConfig, apply_migrations, get_connection
from worker.consumer import RabbitMQConsumer
from worker.processor import WorkerTaskProcessor


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    db_config = DatabaseConfig.from_env()
    rmq_config = RabbitMQConfig.from_env()

    with get_connection(db_config) as conn:
        apply_migrations(conn)

    processor = WorkerTaskProcessor(db_config=db_config, max_retries=rmq_config.max_retries)
    consumer = RabbitMQConsumer(handler=processor.handle_message, config=rmq_config)

    def _handle_signal(signum, frame) -> None:
        consumer.stop()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    try:
        consumer.consume_forever()
    finally:
        processor.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
