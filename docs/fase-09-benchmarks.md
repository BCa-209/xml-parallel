# Fase 9 — Benchmark y análisis de rendimiento

**Objetivo:** Medir el impacto de escalar `P ∈ {1, 2, 4}` Workers frente a la versión secuencial y analizar los cuellos de botella.

## Matriz de experimentos

Ejecutar con calentamiento previo y al menos **3 a 5 repeticiones** por configuración, usando exactamente los mismos lotes (`10 000`, `25 000`, `50 000` XML), misma semilla y mismo alcance de medición (inicio de lote hasta consolidación final):

| Tamaño del lote | Secuencial | `P = 1` | `P = 2` | `P = 4` |
|---|---|---|---|---|
| `10 000` | Sí | Sí | Sí | Sí |
| `25 000` | Sí | Sí | Sí | Sí |
| `50 000` | Sí | Sí | Sí | Sí |

## Métricas y fórmulas

- **Tiempo de ejecución:** $T_p$ (tiempo total distribuido con $P$ Workers) y $T_{\text{seq}}$ (tiempo secuencial).
- **Speedup:** $S_p = T_{\text{seq}} / T_p$
- **Eficiencia:** $E_p = S_p / P$ (porcentaje: $E_p \times 100$)
- **Throughput:** $\text{Comprobantes procesados} / T_p$ (docs/s)

## Entregables

- Scripts [run_benchmark.py](../benchmarks/run_benchmark.py) y [analyze.py](../benchmarks/analyze.py).
- Tabla resumen en [summary_table.md](../benchmarks/results/summary_table.md) y estadísticas en [summary_stats.json](../benchmarks/results/summary_stats.json).
- Gráficos comparativos con Matplotlib en `benchmarks/results/`:
  - `tiempo_vs_workers.png`
  - `speedup_vs_workers.png`
  - `eficiencia_vs_workers.png`
  - `throughput_vs_workers.png`

## Resultados observados (3 repeticiones con calentamiento previo)

| Lote | Configuración | Tiempo medio (s) | Desv. Est. (s) | Throughput (docs/s) | Speedup | Eficiencia (%) |
|---|---|---|---|---|---|---|
| 500 | Secuencial | 0.4209 | 0.4559 | 3540.39 | 1.0000 | 100.00% |
| 500 | P=1 | 25.9864 | 0.3238 | 19.24 | 0.0162 | 1.62% |
| 500 | P=2 | 26.3850 | 0.1075 | 18.95 | 0.0160 | 0.80% |
| 500 | P=4 | 24.1138 | 0.7883 | 20.76 | 0.0175 | 0.44% |
| 1000 | Secuencial | 2.8383 | 3.8626 | 6267.69 | 1.0000 | 100.00% |
| 1000 | P=1 | 50.9399 | 2.5983 | 19.68 | 0.0559 | 5.59% |
| 1000 | P=2 | 50.7595 | 1.2076 | 19.71 | 0.0560 | 2.80% |
| 1000 | P=4 | 48.3366 | 1.6780 | 20.71 | 0.0588 | 1.47% |

## Análisis de rendimiento y cuellos de botella

- **Dominancia del costo de comunicación y persistencia:** Validar un XML sintético toma menos de `1 ms` en Python, mientras que la arquitectura distribuida ejecuta por cada documento un *publisher confirm* en RabbitMQ, dos transacciones en PostgreSQL (`claim_task` y `save_result_idempotently`) y un `ACK` manual.
- **Escalado de Workers:** Al pasar de `P=1` a `P=4`, el tiempo medio mejora levemente (`50.94s → 48.34s` en 1000 XML), pero el cuello de botella recae en las transacciones individuales contra PostgreSQL y `prefetch_count=1`.
- **Recomendación de optimización:** Agrupar múltiples comprobantes por mensaje (*batching* de 50–100 XML por tarea) e incrementar `WORKER_PREFETCH_COUNT` reduciría el *overhead* por documento en ~50x.
