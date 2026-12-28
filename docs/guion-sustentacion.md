# Guion de Sustentación (10 minutos) — XML-PARALLEL

| Tiempo | Sección | Puntos clave y comandos en vivo |
|---|---|---|
| `0:00–1:30` | **Problema, objetivo y arquitectura** | Explicar el procesamiento paralelo de comprobantes XML sintéticos, la necesidad de equivalencia exacta frente a la versión secuencial, y el flujo `Master → RabbitMQ → Workers → PostgreSQL` en Kubernetes. |
| `1:30–3:00` | **Despliegue y estado en Kubernetes** | Mostrar `kubectl get pods -n xml-parallel` y `kubectl get services -n xml-parallel` en Minikube (`master`, `postgres-0`, `rabbitmq-0`, `worker`). |
| `3:00–4:30` | **Ejecución con `P = 1`** | Verificar `kubectl scale deployment/worker --replicas=1 -n xml-parallel` y ejecutar un lote con `kubectl exec -n xml-parallel deploy/master -- python -m master.main --input ...`. |
| `4:30–6:00` | **Escalado y ejecución con `P = 4`** | Escalar en vivo con `kubectl scale deployment/worker --replicas=4 -n xml-parallel`, mostrar `kubectl get pods -n xml-parallel` y observar los 4 Pods consumiendo de `xml_tasks`. |
| `6:00–8:00` | **Caída de un Worker y recuperación** | Ejecutar `.\tests\failure\run_fault_demo.ps1` (o eliminar un Pod Worker con `kubectl delete pod <pod> -n xml-parallel` durante un lote de `500` XML) y mostrar que Kubernetes crea el reemplazo, `failed=0` y los resultados coinciden 100% con `sequential_results.json`. |
| `8:00–9:30` | **Resultados de integridad y rendimiento** | Mostrar la tabla en `benchmarks/results/summary_table.md` y los 4 gráficos PNG (`tiempo`, `speedup`, `eficiencia`, `throughput`), explicando por qué las transacciones individuales en PostgreSQL y la latencia AMQP dominan cuando la tarea unitaria es `< 1 ms`. |
| `9:30–10:00` | **Conclusiones** | Resumir garantías (*at-least-once* + idempotencia con `UNIQUE (task_id)`), lecciones sobre granularidad de tareas y mejoras futuras (*batching* por mensaje). |
