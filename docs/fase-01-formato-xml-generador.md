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

- Módulo `generator/` con plantilla XML ([comprobante.xml](../generator/templates/comprobante.xml)) y CLI ([generate.py](../generator/generate.py)).
- Especificación del formato en [formato-xml.md](formato-xml.md).
- Pruebas unitarias en [test_generator.py](../tests/unit/test_generator.py).
- Manifiesto de datos esperados (`manifest.json` y `manifest.csv`) generado por ejecución.

## Uso del generador

```powershell
.\.venv\Scripts\python.exe -m generator.generate --count 100 --seed 42
.\.venv\Scripts\python.exe -m generator.generate --count 10000 --seed 42
.\.venv\Scripts\python.exe -m generator.generate --count 25000 --seed 42
.\.venv\Scripts\python.exe -m generator.generate --count 50000 --seed 42
```

## Validación ejecutada

- `pytest -v tests/unit/test_generator.py`: **3 pruebas aprobadas** (conteo exacto y manifiestos, reproducibilidad byte a byte con la misma semilla, cobertura de los 7 tipos de caso y aritmética válida).
- Generación verificada para lotes de `100` (`valid=80, invalid=20`) y `10 000` (`valid=8000, invalid=2000`) documentos con `--seed 42`.
