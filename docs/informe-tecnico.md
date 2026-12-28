# Informe Técnico — XML-PARALLEL

## 1. Introducción y objetivos

**XML-PARALLEL** es un sistema distribuido diseñado para validar y consolidar lotes reproducibles de comprobantes electrónicos XML sintéticos (datos de demostración, no tributarios ni oficiales de SUNAT), comparando una implementación **secuencial de referencia** frente a una arquitectura **Master–Worker** desacoplada y tolerante a fallos.

El objetivo principal es garantizar **equivalencia lógica exacta**, **cero pérdida de tareas** y **cero resultados duplicados** ante caídas de nodos trabajadores, además de cuantificar el rendimiento (*tiempo*, *speedup*, *eficiencia* y *throughput*) al variar el número de réplicas $P \in \{1, 2, 4\}$.

## 2. Arquitectura

El sistema separa la coordinación, el encolamiento, el procesamiento y la persistencia:

```text
  Lote XML ──> Master (dispatcher) ──> RabbitMQ (cola durable + DLQ)
                    │                         │
                    │ (polling /              ├──> Worker 1 ──┐
                    │  consolidación)         ├──> Worker 2 ──┼──> PostgreSQL
                    v                         └──> Worker P ──┘    (runs, tasks, results)
           Resultados ordenados
```

- **Generador (`generator/`):** Produce lotes reproducibles (`--count`, `--seed`) con 7 casos de prueba (válido, XML mal formado, campo ausente, importe inválido, inconsistencia aritmética, ID duplicado y fecha inválida).
- **Procesador compartido (`processor/`):** Implementa las mismas reglas de parseo y validación tanto para `sequential/` como para `worker/`.
- **Broker (`RabbitMQ 3.13`):** Cola principal durable (`xml_tasks`), mensajes persistentes (`delivery_mode=2`), `prefetch_count=1`, confirmación manual (`ACK`) y *Dead Letter Queue* (`xml_tasks_dlq`).
- **Persistencia (`PostgreSQL 16`):** Tablas `runs`, `tasks` y `results` con clave foránea y restricción `UNIQUE (task_id)`.
- **Orquestación (`Kubernetes / Minikube`):** Despliegue declarativo en el namespace `xml-parallel` con `StatefulSet` y `PVC` para bases de datos, y `Deployment` escalable para `worker`.

## 3. Implementación

- **Contenerización:** Imágenes `xml-parallel-master:latest` y `xml-parallel-worker:latest` sobre `python:3.12-slim`, ejecutadas como usuario no privilegiado `appuser` y configuradas exclusivamente mediante variables de entorno (`ConfigMap` + `Secret` en Kubernetes).
- **Comunicación e idempotencia:** No se asume una transacción distribuida 2PC entre RabbitMQ y PostgreSQL. Se implementa entrega *at-least-once* combinada con persistencia idempotente: cada Worker ejecuta `INSERT INTO results ... ON CONFLICT (task_id) DO NOTHING` y actualiza `tasks.status = 'completed'` dentro de la misma transacción PostgreSQL, enviando `ACK` a RabbitMQ **únicamente después** de confirmar la transacción.

## 4. Tolerancia a fallos

La resiliencia se validó mediante pruebas automatizadas (`tests/integration/test_broker.py`, `tests/integration/test_persistence.py`) y una prueba en vivo sobre Minikube (`tests/failure/run_fault_demo.ps1`):

1. Se desplegó un lote de `500` XML (`seed=42`) en Kubernetes con `2` réplicas Worker (`run_id=run-k8s-fault-20261228060504`).
2. Durante el procesamiento se eliminó en caliente el Pod `worker-85f8cf6498-96265` (`kubectl delete pod`).
3. Kubernetes creó el Pod de reemplazo automáticamente y RabbitMQ reentregó los mensajes no confirmados al Worker disponible.
4. Al finalizar (`2.5075s`), la consolidación arrojó `processed=500`, `valid=416`, `invalid=84`, `failed=0`, con **100% de coincidencia exacta** frente a `sequential_results.json` y **0 duplicados**.

## 5. Resultados y conclusiones

Se ejecutaron `24` corridas de benchmark (`3` repeticiones con calentamiento previo) para lotes de `500` y `1000` XML comparando la versión secuencial frente a $P \in \{1, 2, 4\}$:

| Lote | Configuración | Tiempo medio (s) | Throughput (docs/s) | Speedup | Eficiencia (%) |
|---|---|---|---|---|---|
| 500 | Secuencial | 0.4209 | 3540.39 | 1.0000 | 100.00% |
| 500 | P=1 | 25.9864 | 19.24 | 0.0162 | 1.62% |
| 500 | P=2 | 26.3850 | 18.95 | 0.0160 | 0.80% |
| 500 | P=4 | 24.1138 | 20.76 | 0.0175 | 0.44% |
| 1000 | Secuencial | 2.8383 | 6267.69 | 1.0000 | 100.00% |
| 1000 | P=1 | 50.9399 | 19.68 | 0.0559 | 5.59% |
| 1000 | P=2 | 50.7595 | 19.71 | 0.0560 | 2.80% |
| 1000 | P=4 | 48.3366 | 20.71 | 0.0588 | 1.47% |

*(Gráficos detallados en `benchmarks/results/`: `tiempo_vs_workers.png`, `speedup_vs_workers.png`, `eficiencia_vs_workers.png`, `throughput_vs_workers.png`.)*

### Conclusiones

- **Correctitud e integridad:** La arquitectura Master–Worker garantiza resultados deterministas idénticos a la referencia secuencial y sobrevive a la caída abrupta de Pods Worker sin pérdida ni duplicación de datos.
- **Análisis de cuello de botella:** Para comprobantes XML livianos (`< 1 ms` de cómputo), el costo por mensaje de *publisher confirms*, dos transacciones PostgreSQL por tarea y `ACK` manual domina el tiempo total (~98% del tiempo es comunicación y persistencia).
- **Línea de mejora:** Agrupar múltiples comprobantes por mensaje (*batching* de 50–100 XML) y aumentar `WORKER_PREFETCH_COUNT` amortizaría el costo de red y base de datos para alcanzar *speedups* positivos.
