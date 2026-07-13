from __future__ import annotations

import streamlit as st
from ui_streamlit.common import api_get, api_get_ui
from ui_streamlit.theme import apply_theme

st.set_page_config(page_title="SQL Explorer", page_icon="🧠", layout="wide")
apply_theme()

st.title("🧠 SQL Explorer")


def _latest_question_id() -> str:
    history = api_get("/v1/questions/history?limit=25")
    if not history.ok:
        return ""
    items = history.json().get("items", [])
    if not items:
        return ""
    return str(items[0].get("question_id", ""))


qid = st.session_state.get("question_id", "")
if not qid:
    qid = _latest_question_id()
    if qid:
        st.session_state["question_id"] = qid

history = api_get_ui("/v1/questions/history?limit=25", "Loading recent questions...")
if history.ok:
    items = history.json().get("items", [])
    question_ids = [str(item.get("question_id", "")) for item in items if item.get("question_id")]
    if question_ids:
        default_index = question_ids.index(qid) if qid in question_ids else 0
        qid = st.selectbox("Question", question_ids, index=default_index)
        st.session_state["question_id"] = qid

if not qid:
    st.warning("No question available yet. Submit a question from Ask Data or select one from Question History.")
    st.stop()

r = api_get_ui(f"/v1/questions/{qid}/sql", "Loading SQL details...")
if not r.ok:
    st.error(r.text)
    st.stop()

payload = r.json()
result = api_get_ui(f"/v1/questions/{qid}/result", "Loading run outcome...")
result_payload = result.json() if result.ok else {}

st.write({
    "question_id": qid,
    "validation_status": result_payload.get("validation_status", "PENDING"),
    "runtime_ms": payload.get("runtime_ms"),
    "row_count": payload.get("row_count"),
})

sql_bundle = payload.get("sql_bundle", {})
if not sql_bundle:
    summary = (result_payload.get("final_answer", {}) or {}).get("executive_summary", "")
    st.info(summary or "No SQL bundle is available for this run. This can happen when the question is blocked before SQL generation.")
    st.stop()

for key, sql in sql_bundle.items():
    with st.expander(f"{key} SQL", expanded=(key == "primary")):
        st.code(sql, language="sql")
        st.write("Safety:", payload.get("sql_safety", {}).get(key, {}))
