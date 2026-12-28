# Fase 8 — Tolerancia a fallos y pruebas de integridad

**Objetivo:** Demostrar experimentalmente que la caída de un Worker o interrupciones transitorias no causan pérdida ni duplicación de resultados.

## Matriz de pruebas

| Escenario | Acción | Resultado esperado |
|---|---|---|
| Caída de Worker | Eliminar un Pod con `kubectl delete pod` durante el lote. | Kubernetes crea un reemplazo y el lote termina completo. |
| Mensaje sin `ACK` | Interrumpir un Worker antes de confirmar. | RabbitMQ reentrega el mensaje a otro Worker. |
| Reentrega | Procesar nuevamente una tarea ya guardada. | La restricción `UNIQUE` impide duplicados. |
| Caída temporal del broker | Reiniciar/interrumpir conexión del consumidor. | El consumidor se reconecta y continúa. |
| Error permanente | Enviar XML defectuoso irrecuperable. | Se registra el error y se enruta a DLQ. |
| Reinicio de Pod | Reiniciar un Worker activo. | Las tareas pendientes siguen disponibles. |

## Comprobaciones obligatorias

- Total de tareas registradas == total de resultados únicos + tareas fallidas en DLQ.
- Cero identificadores duplicados en `results`.
- Cero diferencias lógicas respecto a la referencia secuencial.

## Entregables

- Script reproducible de caída y recuperación en Kubernetes: [run_fault_demo.ps1](../tests/failure/run_fault_demo.ps1).
- Verificador SQL de integridad y cero duplicados: [verify_integrity.py](../tests/failure/verify_integrity.py).
- Pruebas automatizadas de reentrega, `ACK` manual, DLQ y transacciones: [test_broker.py](../tests/integration/test_broker.py) y [test_persistence.py](../tests/integration/test_persistence.py).

## Evidencia ejecutada en Minikube

- Lote de `500` XML (`seed=42`) ejecutado en Kubernetes con `2` réplicas Worker (`run_id=run-k8s-fault-20261228060504`).
- Eliminación en caliente del Pod `worker-85f8cf6498-96265`; Kubernetes creó el reemplazo y el lote completó en `2.5075s` (`processed=500`, `valid=416`, `invalid=84`, `failed=0`).
- Comparación exacta contra `sequential_results.json`: **100% de coincidencia lógica, 0 pérdidas, 0 duplicados**.
