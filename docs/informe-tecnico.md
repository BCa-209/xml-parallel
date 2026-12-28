# Informe Técnico: XML-PARALLEL
## Sistema Distribuido Tolerante a Fallos para el Procesamiento Paralelo de Comprobantes Electrónicos XML

**Proyecto:** `xml-parallel`  
**Repositorio:** https://github.com/BCa-209/xml-parallel  
**Tecnologías:** Python 3.12, RabbitMQ 3.13, PostgreSQL 16, Docker 28.4, Kubernetes (Minikube 1.39), FastAPI, Streamlit, Matplotlib  

---

## 1. Resumen Ejecutivo e Introducción

### 1.1 Planteamiento del problema
El procesamiento masivo de comprobantes electrónicos en formato XML requiere analizar la estructura sintáctica, verificar reglas de negocio aritméticas y de formato, y consolidar los resultados de forma determinista. Una ejecución secuencial procesa los documentos uno tras otro en un único hilo, lo que limita el escalado cuando el volumen crece hacia decenas de miles de archivos o cuando se incorpora lógica de validación más costosa. Además, en entornos productivos los nodos de cómputo pueden fallar en medio de un lote, por lo que se requiere tolerancia a fallos sin pérdida ni duplicidad de resultados.

### 1.2 Alcance y objetivos
**XML-PARALLEL** implementa una arquitectura distribuida basada en el patrón **Master–Worker** con comunicación asíncrona por paso de mensajes, persistencia transaccional idempotente, contenerización reproducible con **Docker** y orquestación en **Kubernetes (Minikube)**. Los documentos utilizados son **datos sintéticos de demostración** generados de forma reproducible (no comprobantes tributarios reales ni validación oficial de SUNAT).

| Objetivo específico | Implementación en XML-PARALLEL |
|---|---|
| **Generación reproducible** | CLI `generator.generate` con `--count`, `--seed` e `--invalid-ratio` (7 tipos de caso) y manifiestos `JSON`/`CSV`. |
| **Referencia secuencial** | Procesador compartido `processor/` ejecutado por `sequential/main.py` como línea base determinista. |
| **Desacoplamiento asíncrono** | Cola durable `xml_tasks`, mensajes persistentes (`delivery_mode=2`), `ACK` manual y `xml_tasks_dlq` en RabbitMQ. |
| **Consistencia e idempotencia** | Tablas `runs`, `tasks` y `results` en PostgreSQL 16 con restricción `UNIQUE (task_id)` y transacciones ACID. |
| **Orquestación y escalado** | Manifiestos YAML en `k8s/` (`Namespace`, `ConfigMap`, `Secret`, `StatefulSet`, `Deployment`, `Service`) con $P \in \{1, 2, 4\}$. |
| **Observabilidad** | API FastAPI (`backend/`) y Dashboard multipágina Streamlit (`dashboard/`) para análisis experimental. |

---

## 2. Arquitectura del Sistema y Modelo de Datos

### 2.1 Arquitectura en Kubernetes (`xml-parallel`)

```mermaid
flowchart LR
    User["Usuario / Cliente"] -->|CLI / kubectl exec| Master["Master Deployment\n(dispatcher + aggregator)"]
    User -->|HTTP :8501| Dash["Dashboard Streamlit\n(NodePort 30851)"]
    Dash -->|HTTP :8000 / JSON| API["Backend FastAPI\n(Service backend)"]
    Master -->|Registra run y tasks| PG[("PostgreSQL 16\nStatefulSet + PVC 1Gi")]
    Master -->|Publica tareas persistentes| RMQ[("RabbitMQ 3.13\nStatefulSet + PVC 1Gi")]
    RMQ -->|basic_qos prefetch=1| W1["Worker Pod 1"]
    RMQ -->|basic_qos prefetch=1| W2["Worker Pod 2"]
    RMQ -->|basic_qos prefetch=1| WP["Worker Pod P"]
    W1 -->|Transacción ACID + UNIQUE| PG
    W2 -->|Transacción ACID + UNIQUE| PG
    WP -->|Transacción ACID + UNIQUE| PG
    API -->|Consultas de lectura + CSV| PG
```

### 2.2 Responsabilidad de los componentes

| Componente | Módulo / Manifiesto | Responsabilidad principal |
|---|---|---|
| **Generador** | `generator/generate.py` | Crea lotes reproducibles de comprobantes XML válidos e inválidos (mal formado, campo ausente, importe negativo/no numérico, inconsistencia aritmética, ID duplicado y fecha inválida). |
| **Procesador compartido** | `processor/xml_parser.py`, `validator.py` | Implementa las reglas únicas de validación (`MALFORMED_XML`, `MISSING_FIELD`, `INVALID_ISSUER_ID`, `INVALID_DATE`, `INVALID_CURRENCY`, `INVALID_AMOUNT`, `ARITHMETIC_MISMATCH`) para asegurar equivalencia entre secuencial y Workers. |
| **Secuencial** | `sequential/main.py` | Procesa el lote sin concurrencia y genera `sequential_results.json` ordenado por `(document_id, filename)`. |
| **Master** | `master/dispatcher.py`, `publisher.py`, `aggregator.py` | Crea `run_id`, registra tareas en PostgreSQL, publica en RabbitMQ con *publisher confirms*, sondea progreso y consolida resultados. |
| **Worker** | `worker/consumer.py`, `processor.py` | Consume de `xml_tasks`, ejecuta `processor/`, persiste idempotentemente y emite `ACK` manual tras el `COMMIT`. |
| **Backend + Dashboard** | `backend/`, `dashboard/` | API REST en FastAPI y panel Streamlit (Resumen, Comparación, Ejecuciones, Infraestructura) con exportación CSV. |

### 2.3 Modelo de datos en PostgreSQL

El esquema (`persistence/migrations/001_initial_schema.sql` y `002_dashboard_metrics.sql`) separa el control de ejecución distribuida del registro histórico de métricas:

- **`runs` (`run_id`, `status`, `total_tasks`, `created_at`, `finished_at`):** Controla el ciclo de vida de cada lote.
- **`tasks` (`task_id`, `run_id`, `document_id`, `filename`, `status`, `attempts`, `last_error`):** Estados `pending`, `processing`, `completed` y `failed`.
- **`results` (`id`, `task_id UNIQUE`, `run_id`, `document_id`, `valid`, `result_json`):** Garantiza como máximo un resultado por tarea.
- **`ejecuciones` y `metricas_ejecucion`:** Almacenan duración, conteos, *throughput*, *speedup* y eficiencia para consulta del Dashboard.

---

## 3. Implementación, Contenerización, Orquestación y Sincronización

### 3.1 Contenerización con Docker
Se construyeron cuatro imágenes reproducibles basadas en `python:3.12-slim` (`docker/Dockerfile.master`, `docker/Dockerfile.worker`, `backend/Dockerfile`, `dashboard/Dockerfile`):

- **Seguridad y ligereza:** Ejecución bajo el usuario no privilegiado `appuser`, exclusión de artefactos locales mediante `.dockerignore` y dependencias fijadas en `requirements.txt`.
- **Configuración externa:** Cero direcciones IP o credenciales en el código; toda parametrización se inyecta mediante variables de entorno (`RABBITMQ_HOST`, `RABBITMQ_PORT`, `DATABASE_HOST`, `WORKER_PREFETCH_COUNT`, `MAX_RETRIES`, `API_BASE_URL`).
- **Comprobaciones de salud:** Cada imagen incorpora `HEALTHCHECK` nativo (conectividad AMQP en `worker`, endpoint `/api/health` en `backend` y `/_stcore/health` en `dashboard`).

### 3.2 Orquestación en Kubernetes (Minikube)
Los manifiestos en `k8s/` aíslan los recursos en el `Namespace` `xml-parallel`:

| Manifiesto | Recurso Kubernetes | Configuración clave |
|---|---|---|
| `configmap.yaml` / `secret.example.yaml` | `ConfigMap` / `Secret` | Variables no sensibles y credenciales desacopladas. |
| `postgres.yaml` / `rabbitmq.yaml` | `StatefulSet` + `Service` + `PVC` | Almacenamiento persistente de `1Gi`, `readinessProbe` y `livenessProbe` (`pg_isready` / TCP `5672`). |
| `master.yaml` / `worker.yaml` | `Deployment` + `Service` | Límites de recursos (`requests: 100m/128Mi`, `limits: 500m/512Mi`) y escalado dinámico `kubectl scale deployment/worker --replicas=P`. |
| `backend-*.yaml` / `dashboard-*.yaml` | `Deployment` + `Service` | Servicio interno `backend:8000` y exposición `NodePort 30851` para `dashboard:8501`. |

### 3.3 Sincronización, exclusión mutua y atomicidad
RabbitMQ y PostgreSQL **no forman una transacción distribuida 2PC**. La consistencia sin condiciones de carrera se logra combinando **entrega *at-least-once*** con **persistencia idempotente**:

1. **Balanceo y control de flujo:** `basic_qos(prefetch_count=1)` evita que un Worker acapare mensajes; cada nodo toma una tarea a la vez.
2. **Exclusión mutua y atomicidad local:** En `save_result_idempotently()`, la inserción en `results` (`ON CONFLICT (task_id) DO NOTHING`) y la actualización `UPDATE tasks SET status = 'completed'` se ejecutan dentro de la **misma transacción PostgreSQL**. Si ocurre un fallo a mitad de camino, el *rollback* evita estados parciales.
3. **Confirmación tardía (`ACK`):** El Worker solo llama a `basic_ack` después de confirmar la transacción en PostgreSQL. Si dos Workers llegan a procesar una tarea reentregada, la restricción `UNIQUE (task_id)` descarta silenciosamente la segunda escritura.

---

## 4. Tolerancia a Fallos y Validación Experimental

### 4.1 Mecanismos de recuperación y suite de pruebas
El sistema cubre seis escenarios de falla mediante pruebas automatizadas en `pytest` (**25/25 pruebas aprobadas**):

| Escenario | Mecanismo aplicado | Resultado verificado |
|---|---|---|
| **Mensaje sin `ACK`** | Caída del consumidor antes de confirmar | RabbitMQ reentrega el mensaje (`test_unacked_message_is_redelivered`). |
| **Reentrega duplicada** | `UNIQUE (task_id)` + `ON CONFLICT DO NOTHING` | Se conserva exactamente 1 fila en `results` (`test_idempotent_result_insert_prevents_duplicates`). |
| **Fallo en transacción** | `with conn.transaction()` | Rollback completo sin filas huérfanas (`test_transaction_rollback_leaves_no_partial_state`). |
| **Error permanente / reintentos** | Contador `x-retry-count` hasta `MAX_RETRIES=3` | Enrutamiento a `xml_tasks_dlq` y estado `failed` (`test_retries_and_dlq_routing`). |
| **Desconexión temporal del broker** | Bucle de reconexión en `consume_forever()` | El Worker se reconecta automáticamente al recuperarse RabbitMQ. |
| **API caída en Dashboard** | `ApiUnavailableError` en `DashboardApiClient` | Informa el error sin inventar métricas (`test_pa09_api_unavailable_raises_clean_error`). |

### 4.2 Demostración en vivo en Minikube (`kubectl delete pod`)
Mediante el script reproducible `tests/failure/run_fault_demo.ps1` se ejecutó un lote de `500` XML (`seed=42`) en Kubernetes con `2` réplicas Worker (`run_id=run-k8s-fault-20261228060504`):

1. A los 2 segundos de iniciado el procesamiento se eliminó en caliente el Pod `worker-85f8cf6498-96265`.
2. Kubernetes creó automáticamente el Pod de reemplazo y RabbitMQ redistribuyó los mensajes sin `ACK`.
3. **Resultado:** El lote finalizó en **`2.5075 s`** (`199.40 docs/s`) con **`processed=500`**, **`valid=416`**, **`invalid=84`**, **`failed=0`**, **0 duplicados** y **100% de coincidencia exacta** frente a `sequential_results.json`.

---

## 5. Análisis de Desempeño, Cuellos de Botella y Conclusiones

### 5.1 Resultados comparativos (Benchmark Fase 9)
Se ejecutaron **24 corridas** (`3` repeticiones por configuración tras calentamiento previo) sobre lotes idénticos de `500` y `1000` XML (`seed=42`) en entorno local contenerizado, midiendo desde el despacho del lote hasta la consolidación final en PostgreSQL:

| Tamaño del lote | Configuración | Tiempo medio (s) | Desv. Est. (s) | Throughput (docs/s) | Speedup ($S_p$) | Eficiencia ($E_p$) |
|---:|---|---:|---:|---:|---:|---:|
| **500** | Secuencial | 0.4209 | 0.4559 | 3540.39 | 1.0000 | 100.00% |
| **500** | Distribuida ($P = 1$) | 25.9864 | 0.3238 | 19.24 | 0.0162 | 1.62% |
| **500** | Distribuida ($P = 2$) | 26.3850 | 0.1075 | 18.95 | 0.0160 | 0.80% |
| **500** | Distribuida ($P = 4$) | 24.1138 | 0.7883 | 20.76 | 0.0175 | 0.44% |
| **1000** | Secuencial | 2.8383 | 3.8626 | 6267.69 | 1.0000 | 100.00% |
| **1000** | Distribuida ($P = 1$) | 50.9399 | 2.5983 | 19.68 | 0.0559 | 5.59% |
| **1000** | Distribuida ($P = 2$) | 50.7595 | 1.2076 | 19.71 | 0.0560 | 2.80% |
| **1000** | Distribuida ($P = 4$) | 48.3366 | 1.6780 | 20.71 | 0.0588 | 1.47% |

*(En el lote de `10 000` XML con lectura directa desde disco en Fase 2, la ejecución secuencial registró `81.1834 s` y `123.18 docs/s`.)*

### 5.2 Gráficos de rendimiento

![Tiempo de ejecución vs. Workers](../benchmarks/results/tiempo_vs_workers.png)

![Speedup vs. Workers](../benchmarks/results/speedup_vs_workers.png)

![Eficiencia vs. Workers](../benchmarks/results/eficiencia_vs_workers.png)

![Throughput vs. Workers](../benchmarks/results/throughput_vs_workers.png)

### 5.3 Análisis de cuellos de botella y balanceo de carga
1. **Granularidad fina frente a *overhead* de red y BD:** Validar un comprobante XML sintético consume menos de `1 ms` de CPU en Python, mientras que cada tarea distribuida ejecuta un *publisher confirm* en RabbitMQ, dos transacciones síncronas en PostgreSQL (`claim_task` y `save_result_idempotently`) y un `ACK` manual (~48 ms por documento). En consecuencia, ~98% del tiempo distribuido corresponde a comunicación y persistencia, produciendo un $S_p < 1$ respecto a la versión secuencial en memoria.
2. **Escalado de $P=1$ a $P=4$:** Al pasar de $P=1$ a $P=4$ en `1000` XML, el tiempo se reduce ligeramente (`50.94 s → 48.34 s`), limitado por la contención en una única instancia PostgreSQL y por el uso de `prefetch_count=1`.
3. **Balanceo de carga:** El esquema `prefetch_count=1` distribuye equitativamente las tareas entre réplicas activas sin sobrecargar a un Worker lento.

### 5.4 Conclusiones y trabajo futuro
- **Correctitud garantizada:** La arquitectura Master–Worker produce resultados **100% idénticos** a la referencia secuencial, mantiene la integridad ante fallos de Pods (`kubectl delete pod`) y ofrece observabilidad completa mediante FastAPI y Streamlit.
- **Lección de ingeniería paralela:** Distribuir tareas de granularidad sub-milisegundo una por mensaje introduce un *overhead* de I/O que supera al cómputo puro.
- **Optimización recomendada:** Agrupar entre `50` y `100` comprobantes por mensaje (*micro-batching*), incrementar `WORKER_PREFETCH_COUNT` y consolidar inserciones por lote en PostgreSQL permitiría amortizar el costo de red/transacción y obtener *speedups* cercanos al lineal en cargas reales.

---

## 6. Referencias y Enlaces del Repositorio

### 6.1 Enlaces del proyecto en GitHub
- **Repositorio principal:** https://github.com/BCa-209/xml-parallel
- **Manifiestos Kubernetes (`/k8s`):** https://github.com/BCa-209/xml-parallel/tree/main/k8s
- **Dockerfiles y Compose (`/docker`):** https://github.com/BCa-209/xml-parallel/tree/main/docker
- **Master, Worker y Procesador:** https://github.com/BCa-209/xml-parallel/tree/main/master | https://github.com/BCa-209/xml-parallel/tree/main/worker | https://github.com/BCa-209/xml-parallel/tree/main/processor
- **Dashboard y API (`/dashboard`, `/backend`):** https://github.com/BCa-209/xml-parallel/tree/main/dashboard | https://github.com/BCa-209/xml-parallel/tree/main/backend
- **Benchmarks y Pruebas de Fallos:** https://github.com/BCa-209/xml-parallel/tree/main/benchmarks | https://github.com/BCa-209/xml-parallel/tree/main/tests/failure

### 6.2 Referencias bibliográficas y documentación técnica
1. **Kubernetes Documentation.** *Workloads, Deployments, StatefulSets and Services.* Cloud Native Computing Foundation (CNCF). https://kubernetes.io/docs/
2. **RabbitMQ Documentation.** *Reliability Guide — Publisher Confirms, Consumer Acknowledgements and Dead Letter Exchanges.* Broadcom / RabbitMQ. https://www.rabbitmq.com/docs/reliability
3. **PostgreSQL Global Development Group.** *PostgreSQL 16 Documentation — Concurrency Control & Transaction Isolation.* https://www.postgresql.org/docs/16/
4. **Docker Inc.** *Dockerfile Reference & Multi-container Compose.* https://docs.docker.com/
5. **FastAPI & Streamlit.** *FastAPI Framework* (https://fastapi.tiangolo.com/) y *Streamlit Documentation* (https://docs.streamlit.io/).

