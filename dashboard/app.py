"""Streamlit entrypoint for the XML-PARALLEL performance and observability dashboard."""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="XML-PARALLEL Dashboard",
    page_icon="📊",
    layout="wide",
)

st.title("XML-PARALLEL — Dashboard de Rendimiento y Observabilidad")
st.markdown(
    """
Esta interfaz consulta exclusivamente la API FastAPI conectada a PostgreSQL para:
- **Resumen:** indicadores generales de ejecuciones y mejor *speedup* comparable.
- **Comparación:** tiempo, *speedup*, eficiencia y *throughput* entre ejecución secuencial y `P ∈ {1, 2, 4}` Workers.
- **Ejecuciones:** historial filtrable, detalle de configuración y exportación CSV.
- **Infraestructura:** estado operativo en tiempo real (separado de los benchmarks).

Usa el menú lateral para navegar entre páginas.
"""
)
