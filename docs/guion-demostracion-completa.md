# Guion Completo de Demostración y Sustentación — XML-PARALLEL

Este documento contiene el **guion paso a paso (10 minutos)**, los **comandos exactos listos para ejecutar en PowerShell** y las **explicaciones técnicas** para demostrar qué es, qué hace y cómo funciona el proyecto frente a cada punto del enunciado.

---

## Checklist previo antes de iniciar la sustentación

Ejecuta estos 3 comandos 5 minutos antes de presentar para asegurarte de que Minikube y el entorno virtual están listos:

```powershell
cd "e:\Computacion Paralela\232036_TrabajoFinal"
.\.venv\Scripts\Activate.ps1
minikube status
```

Si Minikube estuviera detenido, inícialo con:

```powershell
minikube start --driver=docker --cpus=4 --memory=4096
```

---

## Bloque 1 (`0:00 – 1:30`): ¿Qué es, qué hace y cómo funciona?

### Qué explicar al jurado
- **Qué es:** **XML-PARALLEL** es un sistema distribuido contenerizado con **Docker** y orquestado en **Kubernetes (Minikube)** para procesar en paralelo lotes masivos (10 000 a 50 000) de comprobantes electrónicos XML sintéticos.
- **Qué hace:** Lee cada XML, verifica su estructura, valida reglas de negocio (RUC emisor de 11 dígitos, fecha ISO válida, moneda `PEN`/`USD`, importes no negativos y consistencia aritmética `subtotal + IGV(18%) = total`), clasifica cada documento como válido o inválido con códigos de error estables y consolida el resumen del lote.
- **Cómo funciona (Patrón Master–Worker + Paso de Mensajes):**
  1. **Master (`master/main.py`):** Recibe el lote, crea un `run_id`, registra todas las tareas en PostgreSQL (`pending`) y las publica en una cola durable de **RabbitMQ** (`xml_tasks`).
  2. **RabbitMQ:** Distribuye las tareas de forma asíncrona entre los Pods **Worker** (`prefetch_count=1` para balanceo justo).
  3. **Workers (`worker/main.py`):** Ejecutan en paralelo la misma lógica compartida de `processor/` que la versión secuencial.
  4. **Sincronización y exclusión mutua (`PostgreSQL`):** Cada Worker reclama la tarea y guarda el resultado en una **transacción ACID** con restricción `UNIQUE (task_id)` (`INSERT ... ON CONFLICT (task_id) DO NOTHING`). Solo **después** de confirmar la transacción envía `ACK` a RabbitMQ. Esto evita condiciones de carrera y duplicados incluso ante reentregas.

### Qué archivos mostrar brevemente en el editor
- `docker/Dockerfile.master` y `docker/Dockerfile.worker` (imagen `python:3.12-slim`, usuario no privilegiado `appuser`, cero IPs ni contraseñas fijas).
- `k8s/configmap.yaml`, `k8s/worker.yaml` (`resources.requests` y `limits` de CPU/memoria) y `persistence/migrations/001_initial_schema.sql` (`UNIQUE (task_id)`).

---

## Bloque 2 (`1:30 – 3:30`): Despliegue desde cero en Kubernetes

> **Objetivo del enunciado:** *Despliegue desde cero (`kubectl apply -f k8s/`), descubrimiento de servicios y configuración por ConfigMap/Secret.*

### Comandos en vivo

```powershell
# 1. (Opcional si ya estaba desplegado) Limpiar para demostrar despliegue desde cero
kubectl delete namespace xml-parallel --ignore-not-found

# 2. Crear namespace y aplicar todos los manifiestos YAML
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/

# 3. Esperar a que todos los Pods estén listos (Ready)
kubectl wait --for=condition=Ready pod --all -n xml-parallel --timeout=180s

# 4. Mostrar Pods y Services (descubrimiento por DNS interno: rabbitmq, postgres, backend)
kubectl get pods -n xml-parallel
kubectl get services -n xml-parallel
```

### Qué señalar en pantalla
- Los Servicios `postgres`, `rabbitmq`, `master`, `backend` y `dashboard` se descubren por **nombre DNS interno** dentro del namespace `xml-parallel` (sin IPs fijas en el código).
- `postgres-0` y `rabbitmq-0` corren como `StatefulSet` con almacenamiento persistente (`PVC`).
- `worker` tiene `requests` (`100m` CPU, `128Mi` RAM) y `limits` (`500m` CPU, `512Mi` RAM).

---

## Bloque 3 (`3:30 – 5:00`): Generación de datos y referencia secuencial

> **Objetivo del enunciado:** *Generador de datos de prueba y versión secuencial de referencia.*

### Comandos en vivo

```powershell
# Generar un lote reproducible de 500 XML con semilla fija (seed=42)
python -m generator.generate --count 500 --seed 42 --output data\demo_500

# Ejecutar la versión secuencial de referencia
python -m sequential.main --input data\demo_500
```

*(Nota: Para lotes de 10 000 a 50 000 XML solo se cambia `--count 10000` o `--count 50000`; `data\run_10000_seed_42` ya se ejecutó en `81.18s` en la versión secuencial.)*

### Qué señalar en pantalla
- El generador produce exactamente `500` XML (válidos e inválidos: mal formados, campos ausentes, importes negativos, inconsistencia aritmética, IDs duplicados y fechas inválidas) junto con `manifest.json` y `manifest.csv`.
- La versión secuencial genera `data\demo_500\sequential_results.json` ordenado determinísticamente por `(document_id, filename)`.

---

## Bloque 4 (`5:00 – 6:30`): Ejecución distribuida con `P = 1` Worker y verificación de equivalencia

> **Objetivo del enunciado:** *Corrida comparativa con 1 réplica y coincidencia exacta con la versión secuencial.*

### Comandos en vivo

```powershell
# Asegurar P = 1 Worker
kubectl scale deployment/worker --replicas=1 -n xml-parallel
kubectl rollout status deployment/worker -n xml-parallel

# Copiar el lote al Pod Master y ejecutar con P = 1
$MasterPod = (kubectl get pods -n xml-parallel -l app=master -o jsonpath="{.items[0].metadata.name}").Trim()
kubectl exec -n xml-parallel $MasterPod -- rm -rf /tmp/demo_500
kubectl cp data\demo_500 "xml-parallel/${MasterPod}:/tmp/demo_500"
kubectl exec -n xml-parallel $MasterPod -- python -m master.main --input /tmp/demo_500 --output /tmp/demo_500/p1_results.json

# Copiar resultado y comprobar equivalencia lógica exacta contra la referencia secuencial
kubectl cp "xml-parallel/${MasterPod}:/tmp/demo_500/p1_results.json" data\demo_500\p1_results.json
python -c "import json; from pathlib import Path; s=json.loads(Path(r'data\demo_500\sequential_results.json').read_text('utf-8')); d=json.loads(Path(r'data\demo_500\p1_results.json').read_text('utf-8')); assert d['results']==s['results'] and d['failed_tasks']==0; print('COINCIDENCIA EXACTA P=1:', d['processed_documents'], 'docs, failed=', d['failed_tasks'])"
```

---

## Bloque 5 (`6:30 – 7:30`): Escalado dinámico a `P = 4` Workers

> **Objetivo del enunciado:** *Escalar los Workers dinámicamente ($P = 1, 2, 4$) y ejecutar corrida comparativa con 4 réplicas.*

### Comandos en vivo

```powershell
# Escalar de 1 a 4 Workers en caliente
kubectl scale deployment/worker --replicas=4 -n xml-parallel
kubectl rollout status deployment/worker -n xml-parallel
kubectl get pods -n xml-parallel -l app=worker

# Ejecutar el mismo lote con P = 4 Workers
kubectl exec -n xml-parallel $MasterPod -- python -m master.main --input /tmp/demo_500 --output /tmp/demo_500/p4_results.json

# Verificar coincidencia exacta con P = 4
kubectl cp "xml-parallel/${MasterPod}:/tmp/demo_500/p4_results.json" data\demo_500\p4_results.json
python -c "import json; from pathlib import Path; s=json.loads(Path(r'data\demo_500\sequential_results.json').read_text('utf-8')); d=json.loads(Path(r'data\demo_500\p4_results.json').read_text('utf-8')); assert d['results']==s['results'] and d['failed_tasks']==0; print('COINCIDENCIA EXACTA P=4:', d['processed_documents'], 'docs, failed=', d['failed_tasks'])"
```

---

## Bloque 6 (`7:30 – 9:00`): Prueba en vivo de Tolerancia a Fallos (`kubectl delete pod`)

> **Objetivo del enunciado:** *El sistema debe completar el procesamiento sin pérdida ni duplicidad de datos si se elimina un Pod Worker durante la ejecución.*

### Comandos en vivo

```powershell
# Ejecutar el script automatizado de caída y recuperación en Kubernetes
.\tests\failure\run_fault_demo.ps1
```

*(Qué ocurre en vivo durante el script:)*
1. Escala `worker` a `2` réplicas y lanza un lote de `500` XML en `master`.
2. A los 2 segundos, elimina en caliente uno de los Pods Worker (`kubectl delete pod <worker-pod> -n xml-parallel`).
3. **Kubernetes** levanta automáticamente un Pod de reemplazo y **RabbitMQ** reentrega los mensajes no confirmados al Worker sobreviviente/reemplazo.
4. Al finalizar, el script compara contra `sequential_results.json` e imprime `FAULT-TOLERANCE VERIFIED: 500 docs, valid=416, invalid=84, 100% match!`.

---

## Bloque 7 (`9:00 – 10:00`): Análisis de Desempeño, Dashboard y Conclusiones

> **Objetivo del enunciado:** *Medir y graficar $T_p$, $S_p$, $E_p$ y Throughput, analizando overhead de comunicación y cuellos de botella.*

### Comandos en vivo (si no tienes los port-forward abiertos)

```powershell
# Exponer el Dashboard y la API en localhost (en otra terminal o en segundo plano)
Start-Process kubectl -ArgumentList "port-forward -n xml-parallel svc/dashboard 8501:8501" -WindowStyle Hidden
Start-Process kubectl -ArgumentList "port-forward -n xml-parallel svc/backend 8000:8000" -WindowStyle Hidden
```

Abre **http://localhost:8501** en el navegador y muestra:
1. **Página `Comparación`:** Gráficos interactivos de Tiempo ($T_p$), Speedup ($S_p$), Eficiencia ($E_p$) y Throughput para `500` y `1000` XML con `P ∈ {1, 2, 4}`, más exportación CSV.
2. **Página `Ejecuciones` e `Infraestructura`:** Historial persistido en PostgreSQL y estado operativo en tiempo real.
3. **Gráficos de Fase 9 (`benchmarks/results/*.png`) y tabla en `docs/informe-tecnico.md`:**
   - **Explicación clave del cuello de botella:** Cada validación XML individual tarda `< 1 ms` en CPU, pero la arquitectura distribuida realiza *publisher confirms* en RabbitMQ, 2 transacciones en PostgreSQL (`claim_task` y `save_result_idempotently`) y `ACK` manual por cada mensaje (~98% del tiempo es comunicación y persistencia).
   - **Cómo mejorar en producción:** Agrupar múltiples comprobantes por mensaje (*batching* de 50–100 XML) y aumentar `WORKER_PREFETCH_COUNT` para amortizar el costo de red y base de datos.

---

## Preguntas frecuentes del jurado (respuestas rápidas)

1. **¿Cómo evitan condiciones de carrera si dos Workers reciben la misma tarea?**
   - La tabla `results` tiene `task_id TEXT NOT NULL UNIQUE` y el guardado usa `INSERT ... ON CONFLICT (task_id) DO NOTHING` dentro de una transacción junto con `UPDATE tasks SET status = 'completed'`. El `ACK` a RabbitMQ solo se envía después del `COMMIT`.
2. **¿Por qué el Speedup fue menor a 1 en los benchmarks de 500 y 1000 XML?**
   - Porque la tarea unitaria (`< 1 ms`) es mucho menor que la latencia de red/disco de RabbitMQ + PostgreSQL por mensaje (`~48 ms`). Esto demuestra experimentalmente el impacto del *overhead* de comunicación y persistencia transaccional cuando la granularidad de la tarea es demasiado fina.
3. **¿Cómo aseguran el balanceo de carga entre Workers?**
   - RabbitMQ usa `basic_qos(prefetch_count=1)`: un Worker no recibe la siguiente tarea hasta confirmar (`ACK`) la actual, repartiendo el trabajo según la capacidad real de cada Pod.
