"""Página 02 — Comparación de rendimiento (Secuencial vs P=1, 2, 4 Workers)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.services.api_client import ApiUnavailableError, DashboardApiClient

st.set_page_config(page_title="Comparación | XML-PARALLEL", layout="wide")
st.header("Comparación de Rendimiento (Benchmarks)")

client = DashboardApiClient()

try:
    all_comp = client.get_comparaciones()
except ApiUnavailableError as exc:
    st.error(f"API no disponible: {exc}")
    st.stop()

if not all_comp:
    st.info("No hay ejecuciones completadas comparables registradas todavía.")
    st.stop()

df = pd.DataFrame(all_comp)
sizes = sorted(df["total_documentos"].unique().tolist())
selected_size = st.selectbox("Tamaño de lote (documentos XML)", sizes)

sub = df[df["total_documentos"] == selected_size].copy()
sub["config"] = sub["workers"].apply(lambda w: "Secuencial" if w == 0 else f"P={w}")

agg = (
    sub.groupby(["workers", "config"], as_index=False)
    .agg(
        duracion_media_s=("duracion_segundos", "mean"),
        throughput_medio=("throughput", "mean"),
        speedup_medio=("speedup", "mean"),
        eficiencia_media_pct=("eficiencia", "mean"),
        repeticiones=("id", "count"),
    )
    .sort_values("workers")
)

col1, col2 = st.columns(2)
with col1:
    fig_time = px.bar(
        agg,
        x="config",
        y="duracion_media_s",
        title=f"Tiempo medio de ejecución ({selected_size} XML)",
        labels={"config": "Configuración", "duracion_media_s": "Tiempo (s)"},
        text_auto=".3f",
    )
    st.plotly_chart(fig_time, use_container_width=True)

with col2:
    fig_tput = px.bar(
        agg,
        x="config",
        y="throughput_medio",
        title=f"Throughput medio ({selected_size} XML)",
        labels={"config": "Configuración", "throughput_medio": "Docs / segundo"},
        text_auto=".2f",
    )
    st.plotly_chart(fig_tput, use_container_width=True)

dist_agg = agg[agg["workers"] > 0]
col3, col4 = st.columns(2)
with col3:
    if dist_agg["speedup_medio"].notna().any():
        fig_spd = px.line(
            dist_agg,
            x="config",
            y="speedup_medio",
            markers=True,
            title=f"Speedup vs. Workers ({selected_size} XML)",
            labels={"config": "Workers", "speedup_medio": "Speedup (T_seq / T_p)"},
        )
        st.plotly_chart(fig_spd, use_container_width=True)
    else:
        st.warning("Speedup no disponible (falta ejecución secuencial comparable para este lote).")

with col4:
    if dist_agg["eficiencia_media_pct"].notna().any():
        fig_eff = px.line(
            dist_agg,
            x="config",
            y="eficiencia_media_pct",
            markers=True,
            title=f"Eficiencia paralela vs. Workers ({selected_size} XML)",
            labels={"config": "Workers", "eficiencia_media_pct": "Eficiencia (%)"},
        )
        st.plotly_chart(fig_eff, use_container_width=True)
    else:
        st.warning("Eficiencia no disponible (falta ejecución secuencial comparable para este lote).")

st.subheader("Valores exactos por configuración")
display_df = agg.copy()
display_df["speedup_medio"] = display_df["speedup_medio"].apply(
    lambda v: f"{v:.4f}" if pd.notna(v) else "N/D"
)
display_df["eficiencia_media_pct"] = display_df["eficiencia_media_pct"].apply(
    lambda v: f"{v:.2f}%" if pd.notna(v) else "N/D"
)
st.dataframe(display_df, use_container_width=True)

csv_bytes = agg.to_csv(index=False).encode("utf-8")
st.download_button(
    label="Exportar tabla comparativa (CSV)",
    data=csv_bytes,
    file_name=f"comparacion_{selected_size}_xml.csv",
    mime="text/csv",
)
