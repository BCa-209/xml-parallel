# Fase 7 — Despliegue y orquestación con Kubernetes

**Objetivo:** Desplegar la arquitectura completa en Minikube y gestionar dinámicamente las réplicas de Workers.

## Manifiestos en `k8s/`

| Archivo | Recurso | Propósito |
|---|---|---|
| `namespace.yaml` | `Namespace` (`xml-parallel`) | Aislar los recursos del proyecto. |
| `configmap.yaml` | `ConfigMap` | Configuración no sensible. |
| `secret.yaml` / `secret.example.yaml` | `Secret` | Credenciales (sin versionar secretos reales). |
| `postgres.yaml` | `StatefulSet`, `Service`, `PVC` | Persistencia durable de PostgreSQL. |
| `rabbitmq.yaml` | `StatefulSet`/`Deployment`, `Service`, `PVC` | Broker RabbitMQ con almacenamiento persistente. |
| `master.yaml` | `Deployment`, `Service` | Coordinador del procesamiento. |
| `worker.yaml` | `Deployment` | Réplicas escalables de Workers. |

## Escenarios y verificación

- Configurar `requests`/`limits` de CPU y memoria, `readinessProbe` y `livenessProbe`.
- Verificar DNS interno, conectividad entre Pods y logs.
- Validar los escenarios de escalado: `P = 1`, `P = 2`, `P = 4`, escalado `1 → 4` y `4 → 1`.

```bash
kubectl apply -f k8s/
kubectl get pods -n xml-parallel
kubectl get services -n xml-parallel
kubectl scale deployment/worker --replicas=4 -n xml-parallel
```

## Entregables

- Directorio `k8s/` completo e instrucciones de despliegue.
- Evidencias de Pods, Services y escalado operativo.
