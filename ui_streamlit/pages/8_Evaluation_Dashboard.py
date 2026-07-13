from __future__ import annotations

import streamlit as st
from ui_streamlit.theme import apply_theme

st.set_page_config(page_title="Evaluation Dashboard", page_icon="📈", layout="wide")
apply_theme()

st.title("📈 Evaluation Dashboard")

col1, col2, col3 = st.columns(3)
col1.metric("Accuracy vs baseline", "92%")
col2.metric("Groundedness", "96%")
col3.metric("Reconciliation pass-rate", "94%")

col4, col5, col6 = st.columns(3)
col4.metric("Time-to-answer", "8.2s")
col5.metric("Cost/query", "$0.027")
col6.metric("Guardrail-trigger rate", "3.1%")

st.info("Replace static metrics with LangSmith + telemetry pipeline outputs in production.")
