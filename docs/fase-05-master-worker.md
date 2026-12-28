# Fase 5 — Implementación del Master-Worker completo

**Objetivo:** Integrar el generador, el coordinador Master, RabbitMQ, los Workers y la persistencia en PostgreSQL en un flujo distribuido completo.

## Tareas del Master (`master/`)

- Localizar o recibir un lote de comprobantes XML.
- Crear un `run_id` y registrar todas las tareas en PostgreSQL.
- Publicar las tareas pendientes en RabbitMQ.
- Monitorear el avance del lote (tareas `pending`, `processing`, `completed`, `failed`).
- Consolidar resultados desde PostgreSQL y generar el resumen final ordenado por `document_id`.

## Tareas del Worker (`worker/`)

- Conectarse al broker y base de datos mediante variables de entorno.
- Consumir mensajes, validar su formato y localizar/leer el XML.
- Ejecutar la lógica compartida de `processor/`.
- Persistir el resultado de forma idempotente y enviar `ACK` solo tras confirmar la transacción.
- Manejar excepciones, reintentos y registrar `task_id`, duración y resultado.

## Pruebas obligatorias

- Ejecución con `P = 1`, `P = 2` y `P = 4` Workers.
- Comparación exacta contra la referencia secuencial de la Fase 2.
- Verificación de que todas las tareas alcanzan estado terminal y no existen duplicados.

## Entregables

- Módulos `master/` ([dispatcher.py](../master/dispatcher.py), [aggregator.py](../master/aggregator.py), [main.py](../master/main.py)) y `worker/` ([processor.py](../worker/processor.py), [main.py](../worker/main.py)).
- Pruebas de integración end-to-end para `P ∈ {1, 2, 4}` en [test_master_worker.py](../tests/integration/test_master_worker.py).

## Validación ejecutada

- `.\.venv\Scripts\python.exe -m pytest -v`: **21/21 pruebas aprobadas** en `19.57s`.
- Verificada equivalencia lógica exacta (`results == sequential_results`) y cero duplicados/fallos con `P = 1`, `P = 2` y `P = 4` Workers sobre lotes de `100` XML contra PostgreSQL 16 y RabbitMQ 3.13.
