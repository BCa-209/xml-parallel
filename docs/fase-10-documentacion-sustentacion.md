# Fase 10 — Documentación, informe y sustentación

**Objetivo:** Entregar un repositorio completamente reproducible, el informe técnico final y el guion de sustentación.

## Revisión final del repositorio

- Verificar ausencia de contraseñas, credenciales o archivos temporales.
- Documentar en `README.md` y `docs/` cómo generar datos, ejecutar la versión secuencial, desplegar en Kubernetes, escalar `P` entre `1`, `2` y `4`, ejecutar pruebas de fallos y reproducir benchmarks.

## Informe técnico (máximo 5 páginas)

1. **Introducción y objetivos:** problema, alcance y volumen de datos (`10 000`–`50 000` XML).
2. **Arquitectura:** diagrama Master–Worker, RabbitMQ, PostgreSQL y Kubernetes.
3. **Implementación:** Docker, manifiestos, comunicación asíncrona e idempotencia.
4. **Tolerancia a fallos:** `ACK` manual, reentrega, DLQ y evidencia de recuperación de Pods.
5. **Resultados y conclusiones:** tablas, gráficos, *speedup*, eficiencia, *throughput* y cuellos de botella.

## Guion de sustentación (10 minutos)

| Tiempo | Demostración |
|---|---|
| `0:00–1:30` | Problema, objetivo y arquitectura. |
| `1:30–3:00` | Despliegue y estado de los servicios en Kubernetes. |
| `3:00–4:30` | Ejecución con `P = 1`. |
| `4:30–6:00` | Ejecución con `P = 4`. |
| `6:00–8:00` | Eliminación de un Pod Worker y recuperación sin pérdida/duplicados. |
| `8:00–9:30` | Resultados de integridad y rendimiento. |
| `9:30–10:00` | Conclusiones. |

## Entregables finales

- Repositorio Git completo y etiquetado.
- Informe técnico de hasta 5 páginas.
- Gráficos, datos de rendimiento y evidencias de tolerancia a fallos.
