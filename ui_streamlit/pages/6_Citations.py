from __future__ import annotations

import streamlit as st
from ui_streamlit.common import api_get_ui, require_question_id
from ui_streamlit.theme import apply_theme

st.set_page_config(page_title="Citations", page_icon="📚", layout="wide")
apply_theme()

st.title("📚 Citations")
qid = require_question_id()

r = api_get_ui(f"/v1/questions/{qid}/result", "Loading citations...")
if not r.ok:
    st.error(r.text)
    st.stop()

payload = r.json()
citations = payload.get("citations", {})

st.subheader("Certified tables used")
st.write(citations.get("tables", []))

st.subheader("Metric definitions")
st.json(citations.get("metrics", {}))

st.subheader("Data freshness")
st.write(citations.get("freshness_timestamp"))

st.subheader("Applied policies")
st.json(citations.get("policies", {}))
