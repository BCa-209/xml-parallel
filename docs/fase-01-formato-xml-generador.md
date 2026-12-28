# Fase 1 — Diseño del formato XML y generación de datos

**Objetivo:** Producir un conjunto de comprobantes XML sintéticos controlado, reproducible y trazable para pruebas secuenciales y distribuidas.

## Alcance y tareas

- Definir el esquema XML simplificado del comprobante sintético (datos de demostración, no tributarios).
- Definir campos obligatorios y tipos: `document_id`, `issuer_id`, `issue_date`, `currency`, `subtotal`, `tax` (IGV) y `total`.
- Definir reglas de negocio y consistencia aritmética (`subtotal + tax == total` según tolerancia acordada).
- Implementar el generador en `generator/` con soporte para:
  - `--count` (lotes de prueba: `100`, `10 000`, `25 000`, `50 000`).
  - `--seed` (semilla aleatoria para reproducibilidad exacta).
  - `--output` (directorios separados por ejecución).
- Generar un manifiesto (`CSV` o `JSON`) con los identificadores, casos esperados y conteo de válidos e inválidos.

## Casos de prueba contemplados

| Caso | Descripción |
|---|---|
| XML válido | Estructura y todos los campos/reglas correctos. |
| XML mal formado | Etiqueta sin cerrar o sintaxis XML inválida. |
| Campo obligatorio ausente | Falta `document_id`, `issue_date` u otro campo requerido. |
| Importe inválido | Monto negativo o formato no numérico. |
| Inconsistencia aritmética | `subtotal + tax` no coincide con `total`. |
| Identificador repetido | Dos archivos del mismo lote comparten `document_id`. |
| Fecha inválida | Fecha fuera de formato ISO (`YYYY-MM-DD`). |

## Entregables

- Módulo `generator/` con plantilla XML y CLI.
- Especificación del formato en `docs/formato-xml.md`.
- Manifiesto de datos esperados y validación de reproducibilidad con la misma semilla.

## Criterio de avance

La cantidad de XML generados coincide exactamente con `--count`, la proporción de válidos/inválidos responde a la configuración y dos ejecuciones con la misma `--seed` producen exactamente el mismo lote.
