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

- Servicio RabbitMQ operativo.
- Productor y consumidor funcionales con `ACK` manual, reentrega y DLQ.
- Pruebas de múltiples consumidores conectados al mismo broker.

## Criterio de avance

Las tareas se distribuyen entre consumidores sin invocación directa del Master y una tarea no confirmada vuelve a estar disponible en la cola.
