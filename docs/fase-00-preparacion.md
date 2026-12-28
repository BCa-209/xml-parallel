# Fase 0 — Definición y preparación del entorno

**Objetivo:** Cerrar las decisiones técnicas y dejar operativo el entorno base antes de implementar el generador y el procesador.

## Alcance de la fase

1. Crear el repositorio Git `xml-parallel` y su `README.md` inicial.
2. Definir la estructura de carpetas del proyecto.
3. Fijar la versión de Python (`3.12`), crear el entorno virtual (`.venv`) y fijar dependencias en `requirements.txt`.
4. Verificar Docker, `kubectl` y preparar el orquestador local (Minikube).
5. Documentar las decisiones técnicas en `docs/decisiones-tecnicas.md`.

## Estado de verificación del entorno

| Requisito | Estado | Detalle |
|---|---|---|
| Repositorio GitHub `xml-parallel` | Completado | https://github.com/BCa-209/xml-parallel |
| `README.md` y `.gitignore` | Completado | Creados y versionados en `main` |
| Python y `venv` | Completado | Python `3.12.3` en `.venv/` y `.python-version` |
| Dependencias fijadas | Completado | `requirements.txt` (`pika`, `psycopg[binary]`, `lxml`, `matplotlib`, `pytest`) |
| Docker | Verificado | Docker `28.4.0` operativo |
| `kubectl` | Verificado | Cliente `v1.34.1` (Kustomize `v5.7.1`) |
| Minikube / Clúster K8s | Pendiente local | `minikube` no está instalado aún; debe instalarse e iniciarse antes de la Fase 7 (`minikube start --cpus=4 --memory=4096`) |
| Documento de decisiones | Completado | [decisiones-tecnicas.md](decisiones-tecnicas.md) |

## Criterio de validación

Antes de iniciar la integración con Kubernetes (Fase 7), verificar que `minikube status` y `kubectl get nodes` muestren el nodo en estado `Ready` con recursos reservados sin agotar la memoria del equipo.
