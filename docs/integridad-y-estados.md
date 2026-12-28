# Integridad, Estados e Idempotencia — XML-PARALLEL

Este documento describe el modelo de persistencia en **PostgreSQL**, el ciclo de vida de las tareas y las garantías de integridad frente a reintentos y caídas de Workers.

## 1. Principio arquitectónico: *At-Least-Once* + Persistencia Idempotente

RabbitMQ y PostgreSQL **no forman una transacción distribuida (2PC)**. En su lugar, el sistema garantiza:

1. **Entrega al menos una vez (*at-least-once*):** RabbitMQ reentrega un mensaje si un Worker cae antes de emitir `ACK`.
2. **Persistencia idempotente:** PostgreSQL impide la duplicación de resultados mediante la restricción `UNIQUE (task_id)` en la tabla `results` y `INSERT ... ON CONFLICT (task_id) DO NOTHING`.
3. **Atomicidad local:** El guardado del resultado en `results` y el cambio de estado de la tarea a `completed` en `tasks` ocurren dentro de la **misma transacción** de PostgreSQL.

## 2. Ciclo de vida de una tarea (`tasks.status`)

```text
   [pending] ──(claim_task)──> [processing] ──(save_result_idempotently)──> [completed]
       ^                             │
       │                             │ (error transitorio, attempts < MAX_RETRIES)
       └───────(mark_task_failed)────┤
       │                             │ (attempts >= MAX_RETRIES -> DLQ)
       │                             v
       └──(recover_stale)        [failed]
```

| Estado | Significado |
|---|---|
| `pending` | Tarea registrada y lista para ser procesada o reintentada. |
| `processing` | Un Worker reclamó la tarea e incrementó `attempts`. |
| `completed` | Resultado persistido de forma única en `results`. Estado terminal. |
| `failed` | Se alcanzó `MAX_RETRIES` o hubo error irrecuperable; la tarea se envía a DLQ. Estado terminal. |

## 3. Recuperación de tareas estancadas y reintentos

- Si un Worker muere abruptamente mientras una tarea está en `processing`, RabbitMQ reentrega el mensaje al desaparecer el consumidor sin `ACK`.
- Adicionalmente, `recover_stale_processing_tasks(conn, run_id, stale_seconds)` permite devolver a `pending` cualquier tarea que permanezca en `processing` más allá del umbral configurado.
- Cuando `mark_task_failed` detecta que `attempts >= MAX_RETRIES`, marca la tarea como `failed` para que quede registrada explícitamente y el mensaje pase a la *Dead Letter Queue* (DLQ).

## 4. Criterio de finalización de un lote (`runs`)

Un lote (`run_id`) se considera finalizado (`is_finished = True`) cuando `total > 0` y todas sus tareas se encuentran en un estado terminal (`completed + failed == total`). En ese momento `finalize_run_if_complete` actualiza `runs.status = 'completed'` y registra `finished_at`.
