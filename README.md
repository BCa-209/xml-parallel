# XML-PARALLEL

Sistema distribuido para procesar comprobantes electrónicos XML sintéticos en paralelo, consolidar resultados sin pérdida ni duplicidad y comparar su rendimiento frente a una implementación secuencial.

> **Nota:** Los documentos procesados son datos sintéticos de demostración, no comprobantes tributarios reales ni una validación oficial de SUNAT.

## Objetivo

Procesar lotes reproducibles de comprobantes XML mediante una arquitectura **Master–Worker** desacoplada con **RabbitMQ**, **PostgreSQL** y **Kubernetes**, garantizando:

- Equivalencia lógica exacta respecto a la versión secuencial.
- Entrega *at-least-once* con persistencia idempotente (sin duplicados ni pérdida de tareas).
- Tolerancia a fallos ante la caída de Pods Worker.
- Medición reproducible de tiempo de ejecución, *speedup*, eficiencia y *throughput* para `P ∈ {1, 2, 4}` Workers.

## Stack tecnológico y versiones del entorno

| Componente | Tecnología | Versión fijada / verificada |
|---|---|---|
| Lenguaje | Python | `3.12.3` (fijada en `.python-version`) |
| Cliente AMQP | `pika` | `1.3.2` |
| Driver PostgreSQL | `psycopg[binary]` | `3.2.6` |
| Parser XML | `lxml` | `5.3.1` |
| Gráficos | `matplotlib` | `3.10.1` |
| Pruebas | `pytest` | `8.3.5` |
| Contenedores | Docker | `28.4.0` |
| Kubernetes | Minikube + `kubectl` | Minikube `v1.39.0`, `kubectl v1.34.1` |
| Broker / BD | RabbitMQ / PostgreSQL | `rabbitmq:3.13-management-alpine` / `postgres:16-alpine` |

## Estructura del proyecto

```text
xml-parallel/
├── generator/          # Generador reproducible de XML sintéticos (Fase 1)
├── processor/          # Lógica compartida de parseo y validación XML (Fase 2)
├── sequential/         # Ejecutable secuencial de referencia (Fase 2)
├── persistence/        # Esquema SQL, repositorios e idempotencia (Fase 3)
├── master/             # Coordinador, publicador y consolidador (Fases 4 y 5)
├── worker/             # Consumidor AMQP y ejecución de tareas (Fases 4 y 5)
├── tests/              # Pruebas unitarias, integración y tolerancia a fallos
├── benchmarks/         # Scripts de medición y gráficos Matplotlib (Fase 9)
├── docker/             # Dockerfiles y docker-compose.yml (Fase 6)
├── k8s/                # Manifiestos de Kubernetes (Fase 7)
├── docs/               # Roadmap, decisiones, informe técnico y guion
├── .gitignore
├── .dockerignore
├── .env.example
├── .python-version
├── requirements.txt
└── README.md
```

## Guía rápida de uso

### 1. Entorno Python y pruebas

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v
```

### 2. Generación de datos (Fase 1)

```powershell
python -m generator.generate --count 100 --seed 42
python -m generator.generate --count 10000 --seed 42
python -m generator.generate --count 50000 --seed 42
```

### 3. Ejecución secuencial de referencia (Fase 2)

```powershell
python -m sequential.main --input data\run_10000_seed_42
```

### 4. Ejecución con Docker Compose (Fase 6)

```powershell
docker build -f docker/Dockerfile.master -t xml-parallel-master:latest .
docker build -f docker/Dockerfile.worker -t xml-parallel-worker:latest .
docker compose -f docker/docker-compose.yml up -d --scale worker=2
docker compose -f docker/docker-compose.yml run --rm master --input /app/data/run_100_seed_42
docker compose -f docker/docker-compose.yml down
```

### 5. Despliegue en Kubernetes / Minikube (Fase 7)

```powershell
minikube start --driver=docker --cpus=4 --memory=4096
minikube image load xml-parallel-master:latest
minikube image load xml-parallel-worker:latest
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl get pods -n xml-parallel
kubectl scale deployment/worker --replicas=4 -n xml-parallel
```

### 6. Prueba de tolerancia a fallos (Fase 8)

```powershell
.\tests\failure\run_fault_demo.ps1
```

### 7. Benchmarks y gráficos (Fase 9)

```powershell
docker compose -f docker/docker-compose.yml up -d postgres rabbitmq --wait
python -m benchmarks.run_benchmark --sizes 500 1000 --repetitions 3
python -m benchmarks.analyze
docker compose -f docker/docker-compose.yml down
```

## Documentación del proyecto

- [Informe técnico final](docs/informe-tecnico.md)
- [Guion de sustentación (10 minutos)](docs/guion-sustentacion.md)
- [Fase 11 — Dashboard FastAPI + Streamlit](docs/fase-11-dashboard.md)
- [Roadmap completo](docs/roadmap_xml_parallel.md)
- [Decisiones técnicas](docs/decisiones-tecnicas.md)
- [Especificación del formato XML](docs/formato-xml.md)
- [Integridad y estados](docs/integridad-y-estados.md)
- Documentación por fase: [Fase 0](docs/fase-00-preparacion.md), [Fase 1](docs/fase-01-formato-xml-generador.md), [Fase 2](docs/fase-02-procesador-secuencial.md), [Fase 3](docs/fase-03-persistencia-integridad.md), [Fase 4](docs/fase-04-broker-rabbitmq.md), [Fase 5](docs/fase-05-master-worker.md), [Fase 6](docs/fase-06-docker.md), [Fase 7](docs/fase-07-kubernetes.md), [Fase 8](docs/fase-08-tolerancia-fallos.md), [Fase 9](docs/fase-09-benchmarks.md), [Fase 10](docs/fase-10-documentacion-sustentacion.md).
