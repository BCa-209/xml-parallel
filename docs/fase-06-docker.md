# Fase 6 — Contenerización con Docker

**Objetivo:** Empaquetar `master` y `worker` en imágenes Docker reproducibles, ligeras y configurables por entorno.

## Alcance y tareas

- Crear `docker/Dockerfile.master` y `docker/Dockerfile.worker` basados en `python:3.12-slim`.
- Instalar dependencias desde `requirements.txt` con versiones fijadas.
- Ejecutar los procesos con un usuario no privilegiado.
- Añadir `.dockerignore` para excluir `.venv/`, `data/`, `.git/` y archivos temporales.
- Configurar toda conexión mediante variables de entorno (sin IPs ni credenciales en código):
  - `RABBITMQ_HOST`, `RABBITMQ_PORT`, `RABBITMQ_USER`, `RABBITMQ_PASSWORD`, `RABBITMQ_QUEUE`
  - `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`, `DATABASE_USER`, `DATABASE_PASSWORD`
  - `WORKER_PREFETCH_COUNT`, `MAX_RETRIES`
- Añadir comprobaciones de salud (*healthchecks*) y probar los contenedores conectados a RabbitMQ y PostgreSQL.

## Entregables

- `docker/Dockerfile.master`, `docker/Dockerfile.worker` y `.dockerignore`.
- Imágenes construibles y verificadas en red Docker local por nombre de servicio.
- Instrucciones de construcción y ejecución local.
