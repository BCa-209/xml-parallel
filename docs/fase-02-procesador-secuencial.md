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

- Procesador reutilizable en `processor/`.
- Ejecutable secuencial en `sequential/main.py`.
- Suite de pruebas unitarias y de integración en `tests/`.
- Archivo de referencia normalizado y ordenado por `document_id` para `100` y `10 000` XML.

## Criterio de avance

La versión secuencial es determinista, cada documento produce exactamente un resultado y todas las reglas de validación están cubiertas por pruebas antes de pasar a la capa distribuida.
