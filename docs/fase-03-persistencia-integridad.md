# Fase 3 — Diseño de persistencia e integridad

**Objetivo:** Garantizar que los resultados sobrevivan a reinicios y que los reintentos o reentregas no generen duplicados.

## Modelo de datos mínimo

| Tabla | Campos principales | Propósito |
|---|---|---|
| `runs` | `run_id`, `status`, `created_at`, `finished_at` | Representa una ejecución o lote. |
| `tasks` | `task_id`, `run_id`, `document_id`, `status`, `attempts` | Controla el estado (`pending`, `processing`, `completed`, `failed`) y reintentos. |
| `results` | `task_id`, `document_id`, `valid`, `result_json` | Almacena el resultado consolidado único por tarea/documento. |

## Reglas críticas de integridad

- **Idempotencia:** Restricción `UNIQUE` en `results` para impedir más de un resultado por tarea/ejecución (`ON CONFLICT DO NOTHING` / manejo transaccional).
- **Atomicidad local:** Guardar el resultado y actualizar el estado de la tarea a `completed` dentro de la misma transacción PostgreSQL.
- **Recuperación:** Mecanismo para detectar tareas estancadas en `processing`, política de reintentos y transición a `failed` / DLQ.
- **Criterio de finalización:** Un lote termina cuando todas sus tareas alcanzan un estado terminal (`completed` o `failed`).

> No existe transacción distribuida entre RabbitMQ y PostgreSQL; se implementa entrega *at-least-once* combinada con persistencia idempotente.

## Entregables

- Esquema SQL y migraciones en `persistence/migrations/`.
- Capa de acceso a datos y repositorios en `persistence/`.
- Pruebas de inserción repetida y atomicidad transaccional.
- Documento `docs/integridad-y-estados.md`.

## Criterio de avance

Procesar dos veces la misma tarea no produce un segundo resultado y una interrupción durante el guardado no deja datos parciales.
