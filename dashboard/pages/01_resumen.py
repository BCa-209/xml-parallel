"""Página 01 — Resumen general de ejecuciones."""

from __future__ import annotations

import streamlit as st

from dashboard.services.api_client import ApiUnavailableError, DashboardApiClient

st.set_page_config(page_title="Resumen | XML-PARALLEL", layout="wide")
st.header("Resumen General")

client = DashboardApiClient()

try:
    ejecuciones = client.list_ejecuciones()
    comparaciones = client.get_comparaciones()
    infra = client.get_infraestructura_estado()
except ApiUnavailableError as exc:
    st.error(f"API no disponible. No es posible mostrar métricas sin conexión al backend.\n\nDetalle: {exc}")
    st.stop()

completadas = [e for e in ejecuciones if e["estado"] == "completada"]
ultima = completadas[0] if completadas else None
total_docs_procesados = sum((e.get("metricas") or {}).get("procesados", 0) for e in completadas)

speedups = [c["speedup"] for c in comparaciones if c.get("speedup") is not None and c["workers"] > 0]
mejor_speedup = f"{max(speedups):.4f}x" if speedups else "N/D"

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total ejecuciones", len(ejecuciones))
c2.metric("Ejecuciones completadas", len(completadas))
c3.metric("Último lote", f"{ultima['total_documentos']} XML" if ultima else "N/D")
c4.metric("Docs procesados", f"{total_docs_procesados:,}")
c5.metric("Mejor speedup comparable", mejor_speedup)

st.subheader("Estado de componentes (operativo)")
i1, i2, i3 = st.columns(3)
i1.info(f"**API:** {infra['api']}")
i2.info(f"**PostgreSQL:** {infra['database']}")
i3.info(f"**RabbitMQ:** {infra['rabbitmq']}")

if ultima:
    st.subheader("Última ejecución completada")
    st.json(ultima)
else:
    st.warning("Aún no hay ejecuciones completadas registradas.")
