from __future__ import annotations

import streamlit as st
from ui_streamlit.common import api_get_ui, api_post_ui
from ui_streamlit.theme import apply_theme, header_bar, section_shell, end_section_shell

st.set_page_config(page_title="HITL Review", page_icon="👤", layout="wide")
apply_theme()

header_bar("👤 HITL Review", "Review blocked answers with the original user question and the model's response before approving or rejecting.")

queue = api_get_ui("/v1/hitl/queue", "Loading HITL queue...")
if not queue.ok:
    st.error(queue.text)
    st.stop()

pending = queue.json().get("pending", [])

if not pending:
    st.info("No items are waiting for human review right now.")
    st.stop()

section_shell("Pending Reviews", "Each review shows the user question and the model response that needs human approval.")

for item in pending:
    question_id = str(item.get("question_id", ""))
    question = str(item.get("question", "")).strip() or "Question text unavailable."
    llm_response = str(item.get("answer", "")).strip() or "No model response available."

    with st.container(border=True):
        st.markdown("#### User Question")
        st.write(question)
        st.markdown("#### LLM Response")
        st.info(llm_response)

        review_col, action_col = st.columns([3.2, 1.8])
        with review_col:
            comment = st.text_area(
                "Reviewer comment",
                key=f"comment_{question_id}",
                placeholder="Optional reviewer notes...",
                label_visibility="collapsed",
            )
        with action_col:
            st.markdown("<div style='height: 0.35rem;'></div>", unsafe_allow_html=True)
            approve = st.button("✅ Approve", key=f"approve_{question_id}", type="primary", use_container_width=True)
            reject = st.button("⛔ Reject", key=f"reject_{question_id}", use_container_width=True)

        if approve:
            r = api_post_ui(
                f"/v1/hitl/{question_id}/approve",
                {"reviewer": "reviewer_1", "comment": comment},
                "Submitting approval...",
            )
            if r.ok:
                st.success("Review approved.")
                st.rerun()
            else:
                st.error(r.text)

        if reject:
            r = api_post_ui(
                f"/v1/hitl/{question_id}/reject",
                {"reviewer": "reviewer_1", "comment": comment},
                "Submitting rejection...",
            )
            if r.ok:
                st.success("Review rejected.")
                st.rerun()
            else:
                st.error(r.text)

end_section_shell()
