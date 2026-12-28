# Fase 4 — Implementación del broker y comunicación asíncrona

**Objetivo:** Desacoplar el Master y los Workers mediante colas durables y entrega confiable en RabbitMQ.

## Alcance y tareas

- Levantar RabbitMQ localmente y definir variables de entorno para conexión y colas.
- Declarar cola principal durable y mensajes persistentes (`delivery_mode=2`).
- Implementar el productor en `master/publisher.py` y el consumidor en `worker/consumer.py`.
- Configurar confirmación manual (`ACK`) ejecutada **solo después** de persistir en PostgreSQL.
- Configurar `prefetch_count`, reintentos limitados y enrutamiento a *Dead Letter Queue* (DLQ).
- Manejar errores de conexión y reconexión automática.
- Considerar patrón *Transactional Outbox* si se requiere atomicidad entre registro de tarea en BD y publicación en cola.

## Flujo de ejecución

1. Master registra lote y tareas en PostgreSQL.
2. Master publica mensajes en RabbitMQ.
3. RabbitMQ entrega cada mensaje a un Worker disponible.
4. Worker procesa el XML mediante `processor/`.
5. Worker guarda resultado y actualiza estado en una transacción PostgreSQL.
6. Worker envía `ACK` a RabbitMQ.
7. Si el Worker cae antes del `ACK`, RabbitMQ reentrega el mensaje a otro Worker, el cual verifica/persiste de forma idempotente.

## Entregables

- Configuración de colas y conexión en [broker.py](../master/broker.py) (`RabbitMQConfig.from_env`).
- Productor en [publisher.py](../master/publisher.py) con colas durables, mensajes persistentes (`delivery_mode=2`) y *publisher confirms*.
- Consumidor en [consumer.py](../worker/consumer.py) con `ACK` manual, `prefetch_count`, reintentos acotados (`x-retry-count`), DLQ y reconexión automática.
- Pruebas de integración contra RabbitMQ real en [test_broker.py](../tests/integration/test_broker.py).

## Validación ejecutada

- Contenedor local `rabbitmq:3.13-management-alpine` (`xml-parallel-rmq`) operativo en puertos `5672` y `15672`.
- `.\.venv\Scripts\python.exe -m pytest -v`: **18/18 pruebas aprobadas** (incluyendo consumo concurrente con 2 Workers, reentrega de mensajes sin `ACK` y enrutamiento a DLQ tras alcanzar `MAX_RETRIES`).
