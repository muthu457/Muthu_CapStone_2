from __future__ import annotations

import time
import requests
import streamlit as st
from ui_streamlit.common import api_get, api_post
from ui_streamlit.theme import apply_theme, card, divider, header_bar, is_compact_nav, section_shell, end_section_shell, subtitle

st.set_page_config(page_title="Ask Data", page_icon="🔎", layout="wide")
apply_theme()

compact_density = is_compact_nav()

header_bar(
    "🔎 Ask Data",
    "Ask natural-language business questions and get validated, chart-ready answers.",
)

section_shell("Question Workspace", "Describe the metric, period, and slice you want explained.")
if compact_density:
    st.caption("Compact mode enabled from sidebar preferences.")
with st.container():
    question = st.text_area(
        "Ask a business question",
        value="Why did margin drop in the Northeast last quarter, and which products drove it?",
        height=140,
        label_visibility="collapsed",
        help="Examples: 'How much sales last quarter?' or 'Why did margin drop in Northeast?'",
    )

    action_col, helper_col = st.columns([1.1, 3.2])
    with action_col:
        submitted = st.button("Submit", type="primary", use_container_width=True)
    with helper_col:
        st.caption("Submit the question to create a run, then open results pages for status, charts, and validation details.")
end_section_shell()

divider()
section_shell("Suggested Questions", "Use these prompts as shortcuts for the cleanest structured answers.")
sug1, sug2 = st.columns(2)
with sug1:
    st.caption("• Which products improved margin this quarter?")
    st.caption("• Why did revenue miss in Midwest?")
with sug2:
    st.caption("• What changed in sales mix last month?")
    st.caption("• Show top regions by margin delta last quarter.")
end_section_shell()

if submitted:
    payload = {
        "question": question,
    }
    try:
        r = api_post("/v1/questions/ask", payload)
        if r.ok:
            body = r.json()
            st.session_state["question_id"] = body["question_id"]
            st.success(f"Question submitted: {body['question_id']}")

            # Fast path UX: poll status for up to ~20s so user gets immediate outcome.
            qid = body["question_id"]
            status_box = st.empty()
            progress = st.progress(0)
            done = False
            for i in range(20):
                s = api_get(f"/v1/questions/{qid}/status")
                if not s.ok:
                    break
                status_payload = s.json()
                status = status_payload.get("status", "RUNNING")
                step = status_payload.get("current_step", "")
                retry = status_payload.get("retry_count", 0)
                status_box.info(f"Running… step={step}, retry={retry}")
                progress.progress(min((i + 1) * 5, 100))

                if status in {"COMPLETED", "FAILED", "HITL", "NEEDS_CLARIFICATION"}:
                    done = True
                    break
                time.sleep(1)

            if done:
                status_box.success("Run finished. Open Results and Charts for the charted answer.")
            else:
                status_box.warning("Still running. Open Logs and Trace for live progress.")
        else:
            st.error(r.text)
    except requests.exceptions.ConnectionError:
        st.error("Backend is unreachable on port 8000. Please restart backend service and retry.")

divider()
st.subheader("Recent questions")
qid = st.session_state.get("question_id", "")
if qid:
    status_hint, page_hint = st.columns(2)
    with status_hint:
        card("Active question", qid)
    with page_hint:
        card("Next step", "Open Results & Charts")
