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

- Scripts `benchmarks/run_benchmark.py` y `benchmarks/analyze.py`.
- Datos crudos en `CSV`/`JSON` con promedios y dispersión.
- Gráficos comparativos con Matplotlib (Tiempo, Speedup, Eficiencia y Throughput vs. Workers) y análisis de cuellos de botella (RabbitMQ, PostgreSQL, CPU/memoria).
