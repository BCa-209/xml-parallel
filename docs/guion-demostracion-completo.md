# Guion Completo de Demostración — XML-PARALLEL

Este documento detalla paso a paso **qué es**, **qué hace** y **cómo funciona** el proyecto **XML-PARALLEL**, con los comandos exactos de PowerShell para ejecutar una demostración en vivo de principio a fin (incluyendo generación de XML, procesamiento secuencial, arquitectura distribuida en Kubernetes, tolerancia a fallos, benchmarks y dashboard).

---

## Parte 1 — Qué es y qué hace el proyecto (Introducción, `0:00–1:30`)

### Qué explicar verbalmente

1. **Qué es:** **XML-PARALLEL** es un sistema distribuido para procesar lotes reproducibles de comprobantes electrónicos XML sintéticos (datos de demostración, no tributarios ni oficiales de SUNAT).
2. **Qué problema resuelve:** Procesar miles de documentos XML validando estructura, campos obligatorios y reglas aritméticas (`subtotal + IGV 18% == total`), comparando una versión **secuencial de referencia** frente a una arquitectura **Master–Worker** desacoplada.
3. **Qué garantiza:**
   - **Equivalencia lógica exacta** frente a la versión secuencial (resultados normalizados y ordenados por `(document_id, filename)`).
   - **Cero pérdidas y cero duplicados** mediante entrega *at-least-once* en **RabbitMQ** + persistencia idempotente en **PostgreSQL** (`UNIQUE (task_id)` y `ON CONFLICT DO NOTHING`).
   - **Tolerancia a fallos y escalado dinámico** en **Kubernetes (Minikube)** con `P ∈ {1, 2, 4}` Workers.
   - **Observabilidad y análisis** mediante una API **FastAPI** y un dashboard **Streamlit**.

### Arquitectura a mostrar

```text
  Lote XML ──> Master (dispatcher) ──> RabbitMQ (cola durable + DLQ)
                    │                         │
                    │ (polling /              ├──> Worker 1 ──┐
                    │  consolidación)         ├──> Worker 2 ──┼──> PostgreSQL
                    v                         └──> Worker P ──┘    (runs, tasks, results,
           Resultados ordenados                                     ejecuciones, metricas)
                                                                          │
                                                                          v
                                                             FastAPI ──> Streamlit Dashboard
```

---

## Parte 2 — Verificación previa del entorno (antes de empezar)

Abre una terminal PowerShell en la raíz del proyecto (`e:\Computacion Paralela\232036_TrabajoFinal`) y activa el entorno virtual:

```powershell
.\.venv\Scripts\Activate.ps1
```

Verifica que Minikube y todos los Pods del namespace `xml-parallel` estén activos:

```powershell
minikube status
kubectl get pods -n xml-parallel
kubectl get services -n xml-parallel
```

**Resultado esperado:** Todos los Pods (`backend`, `dashboard`, `master`, `postgres-0`, `rabbitmq-0`, `worker`) en estado `1/1 Running`.

*(Si Minikube estuviera detenido, inícialo con `minikube start --driver=docker --cpus=4 --memory=4096` y aplica `kubectl apply -f k8s/`).*

---

## Parte 3 — Demostración paso a paso en vivo

### Paso 1: Generación reproducible de comprobantes XML (Fase 1)

**Qué mostrar:** Cómo el generador crea lotes controlados con una semilla fija (`--seed 42`) incluyendo casos válidos y 6 tipos de errores (`malformed_xml`, `missing_field`, `invalid_amount`, `arithmetic_mismatch`, `duplicate_id`, `invalid_date`).

```powershell
python -m generator.generate --count 100 --seed 42
```

**Qué señalar en pantalla:**
- El desglose automático: `total=100, valid=80, invalid=20, seed=42`.
- Los archivos generados en `data\run_100_seed_42\xml\` y los manifiestos `manifest.json` y `manifest.csv`.

---

### Paso 2: Procesamiento secuencial de referencia (Fase 2)

**Qué mostrar:** La lógica compartida (`processor/`) ejecutándose de forma determinista sin concurrencia.

```powershell
python -m sequential.main --input data\run_100_seed_42
```

**Qué señalar en pantalla:**
- Tiempo total, *throughput* (`docs/s`), válidos, inválidos y duplicados detectados.
- El archivo `data\run_100_seed_42\sequential_results.json` ordenado determinísticamente por `(document_id, filename)`.

---

### Paso 3: Escalado dinámico en Kubernetes con `P = 1` y `P = 4` (Fases 5 y 7)

**Qué mostrar:** Cómo Kubernetes administra las réplicas del `Deployment/worker` y cómo todas se conectan automáticamente a RabbitMQ (`rabbitmq:5672`) y PostgreSQL (`postgres:5432`) por DNS interno.

1. Escalar a **1 Worker** (`P = 1`):

```powershell
kubectl scale deployment/worker --replicas=1 -n xml-parallel
kubectl rollout status deployment/worker -n xml-parallel
kubectl get pods -n xml-parallel
```

2. Escalar a **4 Workers** (`P = 4`):

```powershell
kubectl scale deployment/worker --replicas=4 -n xml-parallel
kubectl rollout status deployment/worker -n xml-parallel
kubectl get pods -n xml-parallel
```

3. Revisar logs de un Worker para demostrar conexión al broker:

```powershell
kubectl logs deployment/worker -n xml-parallel --tail=10
```

**Qué señalar:** La línea `Worker connected to RabbitMQ at rabbitmq:5672 (queue=xml_tasks, prefetch=1)`.

---

### Paso 4: Prueba en vivo de tolerancia a fallos (Fase 8)

**Qué mostrar:** Qué pasa si un Pod Worker muere abruptamente en mitad de un lote de `500` documentos XML.

```powershell
.\tests\failure\run_fault_demo.ps1
```

**Qué ocurre automáticamente durante el script (explícalo mientras corre):**
1. Genera `500` XML y calcula la referencia secuencial (`sequential_results.json`).
2. Ajusta a `2` Workers y lanza `master` dentro del clúster.
3. En pleno procesamiento, ejecuta `kubectl delete pod <worker-pod>` sobre uno de los Workers.
4. **Kubernetes** levanta un Pod de reemplazo; **RabbitMQ** reentrega las tareas que no habían recibido `ACK`; **PostgreSQL** evita duplicados con `UNIQUE (task_id)`.
5. Al terminar, compara el resultado distribuido contra `sequential_results.json` y confirma: `failed=0`, `0` duplicados y **100% de coincidencia lógica**.

---

### Paso 5: Pruebas automatizadas de integridad y aceptación (Fases 3, 4, 5 y 11)

**Qué mostrar:** La suite `pytest` verificando unitarios, idempotencia en PostgreSQL, `ACK`/DLQ en RabbitMQ y criterios `PA-01..PA-10` de la API FastAPI (requiere `postgres` y `rabbitmq` de Docker Compose activos si se corre fuera de Minikube):

```powershell
docker compose -f docker/docker-compose.yml up -d postgres rabbitmq --wait
pytest -v
docker compose -f docker/docker-compose.yml down
```

**Resultado esperado:** `25 passed`.

---

### Paso 6: Benchmarks, gráficos y Dashboard interactivo (Fases 9 y 11)

1. Abre **dos terminales adicionales** (o en segundo plano) para exponer el Dashboard y la API desde Minikube hacia `localhost`:

```powershell
# Terminal A — Dashboard Streamlit
kubectl port-forward -n xml-parallel svc/dashboard 8501:8501
```

```powershell
# Terminal B — API FastAPI (opcional para mostrar Swagger)
kubectl port-forward -n xml-parallel svc/backend 8000:8000
```

2. *(Si aún no se han cargado los datos de benchmark en el PostgreSQL de Minikube)*:

```powershell
$BackendPod = (kubectl get pods -n xml-parallel -l app=backend -o jsonpath="{.items[0].metadata.name}").Trim()
kubectl exec -n xml-parallel $BackendPod -- mkdir -p /tmp/seed/benchmarks/results
kubectl cp benchmarks/import_to_db.py "xml-parallel/${BackendPod}:/tmp/seed/import_to_db.py"
kubectl cp benchmarks/results/benchmark_raw.csv "xml-parallel/${BackendPod}:/tmp/seed/benchmarks/results/benchmark_raw.csv"
kubectl exec -n xml-parallel $BackendPod -- sh -c "cd /tmp/seed && PYTHONPATH=/app python /tmp/seed/import_to_db.py"
```

3. Abre en el navegador:
   - **Dashboard Streamlit:** `http://localhost:8501`
   - **Documentación OpenAPI (FastAPI):** `http://localhost:8000/docs`

4. **Recorrido dentro del Dashboard:**
   - **01 Resumen:** Mostrar total de ejecuciones (`24`), documentos procesados, último lote y estado operativo (`API`, `PostgreSQL`, `RabbitMQ`).
   - **02 Comparación:** Seleccionar el lote (`500` o `1000` XML), mostrar los 4 gráficos (Tiempo, Throughput, Speedup, Eficiencia), la tabla exacta y el botón **Exportar tabla comparativa (CSV)**.
   - **03 Ejecuciones:** Probar los filtros (`Tipo`, `Estado`, `Workers`), seleccionar una ejecución para ver su JSON completo y descargar su CSV desde FastAPI (`/api/ejecuciones/{id}/exportar`).
   - **04 Infraestructura:** Mostrar el estado operativo en tiempo real y explicar que está separado de los benchmarks controlados.

---

## Parte 4 — Cierre y conclusiones clave (`9:00–10:00`)

1. **Integridad demostrada:** La combinación *at-least-once* (RabbitMQ con `ACK` manual tras transacción) + persistencia idempotente (`UNIQUE (task_id)` en PostgreSQL) garantiza cero pérdidas y cero duplicados incluso ante la eliminación de Pods en caliente.
2. **Análisis de rendimiento:** Con XML pequeños (`< 1 ms` de cómputo), el cuello de botella está en las transacciones individuales a PostgreSQL y la latencia por mensaje en RabbitMQ (`~98%` del tiempo total).
3. **Mejora futura:** Agrupar múltiples XML por mensaje (*batching* de 50–100 documentos) y aumentar `WORKER_PREFETCH_COUNT` amortizaría la sobrecarga de red y base de datos para lograr *speedups* positivos.
