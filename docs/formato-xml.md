# Especificación del Formato XML — XML-PARALLEL

> **Aviso:** Los comprobantes definidos en este documento son **datos sintéticos de demostración**. No representan comprobantes tributarios reales ni implementan validaciones oficiales de SUNAT.

## 1. Estructura del documento XML

Cada comprobante es un archivo UTF-8 con nodo raíz `<comprobante>`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<comprobante>
  <document_id>COMP-000001</document_id>
  <issuer_id>20123456789</issuer_id>
  <issue_date>2026-01-15</issue_date>
  <currency>PEN</currency>
  <subtotal>100.00</subtotal>
  <tax>18.00</tax>
  <total>118.00</total>
</comprobante>
```

## 2. Campos obligatorios y tipos

| Campo | Tipo | Regla de validación |
|---|---|---|
| `document_id` | Texto | Obligatorio, no vacío. Formato estándar: `COMP-XXXXXX` (6 dígitos). Debe ser único dentro de un mismo lote. |
| `issuer_id` | Texto | Obligatorio, exactamente 11 dígitos numéricos. |
| `issue_date` | Fecha | Obligatorio, formato ISO `YYYY-MM-DD` y fecha calendario válida. |
| `currency` | Texto | Obligatorio, valores permitidos: `PEN` o `USD`. |
| `subtotal` | Decimal | Obligatorio, numérico `>= 0.00` (2 decimales). |
| `tax` | Decimal | Obligatorio, numérico `>= 0.00`. Debe corresponder al 18% del subtotal: `|tax - round(subtotal * 0.18, 2)| <= 0.01`. |
| `total` | Decimal | Obligatorio, numérico `>= 0.00`. Debe cumplir consistencia aritmética: `|(subtotal + tax) - total| <= 0.01`. |

## 3. Casos válidos e inválidos del generador

| `case_type` | Descripción | Resultado esperado (`valid`) |
|---|---|---|
| `valid` | Estructura XML correcta y todas las reglas de negocio cumplidas. | `true` |
| `malformed_xml` | Etiqueta sin cerrar o sintaxis XML corrupta. | `false` |
| `missing_field` | Ausencia de un campo obligatorio (`document_id`, `issue_date`, `subtotal`, etc.). | `false` |
| `invalid_amount` | Importe negativo o valor no numérico en `subtotal`, `tax` o `total`. | `false` |
| `arithmetic_mismatch` | `subtotal + tax` no coincide con `total` (o `tax` no coincide con el 18%). | `false` |
| `duplicate_id` | El `document_id` repite el de otro comprobante previo del mismo lote. | `false` |
| `invalid_date` | Fecha con formato incorrecto o inexistente (ej. `2026-02-30` o `15/01/2026`). | `false` |

## 4. Códigos de error estables

Para garantizar la comparación determinista entre la implementación secuencial (Fase 2) y la distribuida (Fase 5), los errores se reportan mediante códigos estables:

- `MALFORMED_XML`
- `MISSING_FIELD`
- `INVALID_ISSUER_ID`
- `INVALID_DATE`
- `INVALID_CURRENCY`
- `INVALID_AMOUNT`
- `ARITHMETIC_MISMATCH`
- `DUPLICATE_ID`
