# Decisiones Técnicas — XML-PARALLEL

Este documento registra las decisiones de arquitectura, herramientas y contratos base definidas en la **Fase 0** del proyecto.

## 1. Stack tecnológico

| Área | Decisión | Justificación |
|---|---|---|
| Lenguaje | **Python 3.12** (`3.12.3`) | Amplio ecosistema para XML (`lxml`), AMQP (`pika`), PostgreSQL (`psycopg`) y gráficos (`matplotlib`), con ruedas binarias estables. |
| Broker de mensajería | **RabbitMQ** | Colas durables, mensajes persistentes, `ACK` manual, prefetch configurable y soporte directo para *Dead Letter Queue* (DLQ). |
| Base de datos | **PostgreSQL** | Transacciones ACID, restricciones `UNIQUE` y claves foráneas para garantizar idempotencia en la persistencia. |
| Contenerización | **Docker** | Empaquetado reproducible de `master` y `worker` con imágenes base ligeras (`python:3.12-slim`) y usuario no privilegiado. |
| Orquestación local | **Kubernetes (Minikube)** | Despliegue declarativo con `Deployment`, `StatefulSet`, `Service`, `ConfigMap`, `Secret`, escalado de réplicas y autorrecuperación de Pods. |
| Visualización y pruebas | **Matplotlib + Pytest** | Generación de gráficos comparativos (tiempo, *speedup*, eficiencia, *throughput*) y suite reproducible de pruebas. |

## 2. Granularidad e identificación de tareas

- **Unidad de trabajo:** En la primera versión, **1 mensaje = 1 comprobante XML**.
- **Identificador de ejecución (`run_id`):** UUID o identificador único por lote ejecutado.
- **Identificador de tarea (`task_id`):** Identificador determinista compuesto por ejecución y comprobante (p. ej. `{run_id}:{document_id}`) o UUID trazable.
- **Carga útil del mensaje:** Incluye `run_id`, `task_id` y la referencia/ubicación del XML (o contenido XML en lotes pequeños), evitando acoplar el protocolo a rutas locales fijas.

## 3. Garantías de entrega, reintentos y DLQ

- **Semántica de entrega:** Entrega **al menos una vez** (*at-least-once*) desde RabbitMQ + **persistencia idempotente** en PostgreSQL. No se asume una transacción distribuida 2PC entre RabbitMQ y PostgreSQL.
- **Confirmación (`ACK`):** El Worker envía `ACK` **únicamente después** de confirmar la transacción en PostgreSQL.
- **Reintentos:** Limitados mediante `MAX_RETRIES`. Si un mensaje falla de forma permanente o excede el máximo de reintentos, se enruta a una **Dead Letter Queue (DLQ)** y se registra en base de datos.

## 4. Consistencia entre versión secuencial y distribuida

- La lógica de parseo y validación vivirá en un módulo compartido (`processor/`).
- Tanto `sequential/` como `worker/` invocarán exactamente las mismas reglas.
- La comparación de resultados se hará sobre registros normalizados y ordenados por `document_id` (nunca por orden de llegada).

## 5. Gestión de configuración y secretos

- Ninguna credencial, contraseña o IP fija se almacenará en el código fuente ni en el repositorio.
- En local se utilizarán variables de entorno (`.env` ignorado por Git) y en Kubernetes `ConfigMap` (parámetros no sensibles) + `Secret` (credenciales).
