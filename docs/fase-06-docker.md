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

- [Dockerfile.master](../docker/Dockerfile.master), [Dockerfile.worker](../docker/Dockerfile.worker), [.dockerignore](../.dockerignore), [.env.example](../.env.example) y [docker-compose.yml](../docker/docker-compose.yml).
- Imágenes `xml-parallel-master:latest` y `xml-parallel-worker:latest` basadas en `python:3.12-slim` con usuario no privilegiado (`appuser`) y `HEALTHCHECK`.

## Construcción y ejecución local con Docker Compose

```powershell
docker build -f docker/Dockerfile.master -t xml-parallel-master:latest .
docker build -f docker/Dockerfile.worker -t xml-parallel-worker:latest .

docker compose -f docker/docker-compose.yml up -d --scale worker=2
docker compose -f docker/docker-compose.yml run --rm master --input /app/data/run_100_seed_42 --output /app/data/run_100_seed_42/docker_results.json
docker compose -f docker/docker-compose.yml down
```

## Validación ejecutada

- Construcción exitosa de `xml-parallel-master:latest` y `xml-parallel-worker:latest`.
- Ejecución end-to-end con `2` contenedores Worker y `1` contenedor Master comunicándose por nombre de servicio (`rabbitmq`, `postgres`) sobre `run_100_seed_42`: `processed=100`, `valid=83`, `invalid=17`, `failed=0`, `elapsed=1.0846s`.
