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

- Módulos `master/` y `worker/` operativos localmente.
- Reporte de equivalencia lógica frente a la ejecución secuencial.
