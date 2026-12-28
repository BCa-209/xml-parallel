"""Página 03 — Historial, filtros y detalle de ejecuciones."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.services.api_client import ApiUnavailableError, DashboardApiClient

st.set_page_config(page_title="Ejecuciones | XML-PARALLEL", layout="wide")
st.header("Historial de Ejecuciones")

client = DashboardApiClient()

f1, f2, f3, f4 = st.columns(4)
tipo_opt = f1.selectbox("Tipo", ["Todos", "secuencial", "distribuida"])
estado_opt = f2.selectbox("Estado", ["Todos", "pendiente", "en_proceso", "completada", "fallida"])
workers_opt = f3.selectbox("Workers", ["Todos", 0, 1, 2, 4])
lote_str = f4.text_input("Tamaño de lote (opcional)", "")

tipo = None if tipo_opt == "Todos" else tipo_opt
estado = None if estado_opt == "Todos" else estado_opt
workers = None if workers_opt == "Todos" else int(workers_opt)
total_docs = int(lote_str) if lote_str.strip().isdigit() else None

try:
    rows = client.list_ejecuciones(
        tipo=tipo,
        total_documentos=total_docs,
        workers=workers,
        estado=estado,
    )
except ApiUnavailableError as exc:
    st.error(f"API no disponible: {exc}")
    st.stop()

if not rows:
    st.info("No se encontraron ejecuciones con los filtros seleccionados.")
    st.stop()

table_rows = []
for r in rows:
    m = r.get("metricas") or {}
    table_rows.append(
        {
            "ID": r["id"],
            "Fecha": r["inicio"],
            "Tipo": r["tipo"],
            "Documentos": r["total_documentos"],
            "Workers": r["workers"],
            "Estado": r["estado"],
            "Duración (s)": r["duracion_segundos"] if r["duracion_segundos"] is not None else "N/D",
            "Procesados": m.get("procesados", "N/D"),
            "Válidos": m.get("validos", "N/D"),
            "Inválidos": m.get("invalidos", "N/D"),
            "Fallidos": m.get("fallidos", "N/D"),
        }
    )

st.dataframe(pd.DataFrame(table_rows), use_container_width=True)

selected_id = st.selectbox("Consultar detalle de ejecución", [r["id"] for r in rows])
if selected_id:
    try:
        detail = client.get_ejecucion(selected_id)
        csv_bytes = client.export_ejecucion_csv(selected_id)
        st.subheader(f"Detalle: {selected_id}")
        st.json(detail)
        st.download_button(
            label="Exportar ejecución (CSV)",
            data=csv_bytes,
            file_name=f"ejecucion_{selected_id}.csv",
            mime="text/csv",
        )
    except ApiUnavailableError as exc:
        st.error(f"Error al consultar detalle: {exc}")
