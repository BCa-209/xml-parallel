# XML-PARALLEL

Sistema distribuido para procesar comprobantes electrónicos XML sintéticos en paralelo, consolidar resultados sin pérdida ni duplicidad y comparar su rendimiento frente a una implementación secuencial.

> **Nota:** Los documentos procesados son datos sintéticos de demostración, no comprobantes tributarios reales ni una validación oficial de SUNAT.

## Objetivo

Procesar lotes reproducibles de entre **10 000 y 50 000 comprobantes XML** mediante una arquitectura **Master–Worker** desacoplada con **RabbitMQ**, **PostgreSQL** y **Kubernetes**, garantizando:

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
| CLI Kubernetes | `kubectl` | `v1.34.1` (Kustomize `v5.7.1`) |
| Broker / BD / Orquestador | RabbitMQ, PostgreSQL, Minikube | Pendientes de despliegue local (Fases 3, 4 y 7) |

## Estructura del proyecto

```text
xml-parallel/
├── generator/          # Generador reproducible de XML sintéticos (Fase 1)
├── processor/          # Lógica compartida de parseo y validación XML (Fase 2)
├── sequential/         # Ejecutable secuencial de referencia (Fase 2)
├── persistence/        # Esquema SQL, repositorios e idempotencia (Fase 3)
├── master/             # Coordinador, publicador y consolidador (Fase 5)
├── worker/             # Consumidor AMQP y ejecución de tareas (Fase 5)
├── tests/              # Pruebas unitarias, integración y fallos
├── benchmarks/         # Scripts de medición y gráficos (Fase 9)
├── docker/             # Dockerfiles de Master y Worker (Fase 6)
├── k8s/                # Manifiestos de Kubernetes (Fase 7)
├── docs/               # Roadmap, decisiones técnicas y documentación por fase
├── .gitignore
├── .python-version
├── requirements.txt
└── README.md
```

*(Los directorios de código se crearán progresivamente conforme avancen las fases del roadmap.)*

## Preparación rápida del entorno local

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Documentación por fases

- [Roadmap completo](docs/roadmap_xml_parallel.md)
- [Decisiones técnicas](docs/decisiones-tecnicas.md)
- [Fase 0 — Definición y preparación del entorno](docs/fase-00-preparacion.md)
- [Fase 1 — Diseño del formato XML y generación de datos](docs/fase-01-formato-xml-generador.md)
- [Fase 2 — Implementación secuencial de referencia](docs/fase-02-procesador-secuencial.md)
- [Fase 3 — Diseño de persistencia e integridad](docs/fase-03-persistencia-integridad.md)
- [Fase 4 — Implementación del broker y comunicación asíncrona](docs/fase-04-broker-rabbitmq.md)
- [Fase 5 — Implementación del Master-Worker completo](docs/fase-05-master-worker.md)
- [Fase 6 — Contenerización con Docker](docs/fase-06-docker.md)
- [Fase 7 — Despliegue y orquestación con Kubernetes](docs/fase-07-kubernetes.md)
- [Fase 8 — Tolerancia a fallos y pruebas de integridad](docs/fase-08-tolerancia-fallos.md)
- [Fase 9 — Benchmark y análisis de rendimiento](docs/fase-09-benchmarks.md)
- [Fase 10 — Documentación, informe y sustentación](docs/fase-10-documentacion-sustentacion.md)
