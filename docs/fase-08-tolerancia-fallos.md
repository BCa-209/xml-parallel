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

- Guiones o pruebas reproducibles en `tests/failure/`.
- Logs de caída/recuperación y consultas SQL de verificación de integridad.
