# Fase 2 — Implementación secuencial de referencia

**Objetivo:** Construir y validar la lógica de negocio correcta de forma determinista y sin concurrencia antes de distribuir el trabajo.

## Alcance y tareas

- Implementar el módulo compartido `processor/` (`xml_parser.py`, `validator.py`, `models.py`):
  - Lectura y análisis XML.
  - Validaciones estructurales y de negocio.
  - Extracción y normalización de campos.
  - Clasificación uniforme en válido/inválido con códigos de error estables (sin mensajes variables).
- Implementar el ejecutable `sequential/main.py` para procesar lotes completos de forma secuencial.
- Medir tiempo total de ejecución y cantidad de documentos procesados.
- Escribir pruebas unitarias por cada regla y pruebas de integración con lotes pequeños (`100` XML).

## Contrato de salida normalizado

```json
{
  "document_id": "COMP-000001",
  "valid": true,
  "issuer_id": "20123456789",
  "issue_date": "2026-01-15",
  "currency": "PEN",
  "subtotal": 100.00,
  "tax": 18.00,
  "total": 118.00,
  "errors": []
}
```

## Entregables

- Procesador reutilizable en `processor/` ([models.py](../processor/models.py), [xml_parser.py](../processor/xml_parser.py), [validator.py](../processor/validator.py)).
- Ejecutable secuencial en [main.py](../sequential/main.py).
- Pruebas unitarias y de integración en [test_processor.py](../tests/unit/test_processor.py) y [test_sequential.py](../tests/integration/test_sequential.py).
- Archivos de referencia normalizados (`sequential_results.json`) ordenados por `(document_id, filename)`.

## Uso del procesador secuencial

```powershell
.\.venv\Scripts\python.exe -m sequential.main --input data\run_100_seed_42
.\.venv\Scripts\python.exe -m sequential.main --input data\run_10000_seed_42
```

## Validación y mediciones iniciales

- `pytest -v`: **12/12 pruebas aprobadas** (`test_generator.py`, `test_processor.py`, `test_sequential.py`).
- **Lote de 100 XML (`seed=42`):** `processed=100`, `valid=83`, `invalid=17`, `duplicates=3`, `elapsed=0.1063s`, `throughput=940.32 docs/s`.
- **Lote de 10 000 XML (`seed=42`):** `processed=10000`, `valid=8333`, `invalid=1667`, `duplicates=319`, `elapsed=81.1834s`, `throughput=123.18 docs/s`.
