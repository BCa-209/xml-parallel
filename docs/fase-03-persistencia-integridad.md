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

- Esquema SQL y migraciones en [001_initial_schema.sql](../persistence/migrations/001_initial_schema.sql).
- Capa de acceso a datos en [database.py](../persistence/database.py) y [repositories.py](../persistence/repositories.py).
- Pruebas de inserción repetida, atomicidad transaccional y recuperación en [test_persistence.py](../tests/integration/test_persistence.py).
- Documento [integridad-y-estados.md](integridad-y-estados.md).

## Validación ejecutada

- Contenedor local `postgres:16-alpine` (`xml-parallel-pg`) operativo en el puerto `5432`.
- `.\.venv\Scripts\python.exe -m pytest -v`: **15/15 pruebas aprobadas** (incluyendo las 3 pruebas de integración contra PostgreSQL real).
