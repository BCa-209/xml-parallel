"""Página 04 — Estado operativo de infraestructura (en tiempo real)."""

from __future__ import annotations

import streamlit as st

from dashboard.services.api_client import ApiUnavailableError, DashboardApiClient

st.set_page_config(page_title="Infraestructura | XML-PARALLEL", layout="wide")
st.header("Infraestructura y Estado Operativo")
st.caption("Información operativa en tiempo real (separada de los resultados de benchmark).")

client = DashboardApiClient()

if st.button("Actualizar estado"):
    st.rerun()

try:
    infra = client.get_infraestructura_estado()
except ApiUnavailableError as exc:
    st.error(f"API no disponible: {exc}")
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("API FastAPI", infra["api"])
c2.metric("PostgreSQL", infra["database"])
c3.metric("RabbitMQ", infra["rabbitmq"])

t1, t2, t3 = st.columns(3)
t1.metric("Tareas en proceso", infra["tareas_activas"])
t2.metric("Tareas pendientes", infra["tareas_pendientes"])
t3.metric("Tareas fallidas", infra["tareas_fallidas"])

st.caption(f"Última actualización (UTC): {infra['ultima_actualizacion']}")
