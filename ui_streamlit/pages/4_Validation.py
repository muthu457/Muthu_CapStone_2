from __future__ import annotations

import pandas as pd
import streamlit as st
from ui_streamlit.common import api_get_ui, require_question_id
from ui_streamlit.theme import apply_theme

st.set_page_config(page_title="Validation", page_icon="✅", layout="wide")
apply_theme()

st.title("✅ Validation")
qid = require_question_id()

r = api_get_ui(f"/v1/questions/{qid}/validation", "Loading validation details...")
if not r.ok:
    st.error(r.text)
    st.stop()

payload = r.json()
status = payload.get("validation_status", "PENDING")
badge = "🟢 PASS" if status == "PASS" else ("🟠 HITL" if status == "HITL" else "🔴 FAIL")
st.subheader(f"Validation status: {badge}")
st.write({"retry_count": payload.get("retry_count", 0)})

checks = pd.DataFrame(payload.get("checks", []))
if not checks.empty:
    st.dataframe(checks)
