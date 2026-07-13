from __future__ import annotations

import pandas as pd
import streamlit as st

from ui_streamlit.common import api_get_ui
from ui_streamlit.theme import apply_theme, card, divider, header_bar, subtitle

st.set_page_config(page_title="Question History", page_icon="🕘", layout="wide")
apply_theme()

header_bar("🕘 Question History", "Browse previous runs, inspect validation states, and reopen any question in one click.")
subtitle("Browse previously asked questions from the persisted backend database.")

limit = st.slider("Rows", min_value=10, max_value=300, value=100, step=10)

r = api_get_ui(f"/v1/questions/history?limit={limit}", "Loading question history...")
if not r.ok:
    st.error(r.text)
    st.stop()

payload = r.json()
items = payload.get("items", [])

if not items:
    st.info("No question history found yet.")
    st.stop()

hist_df = pd.DataFrame(items)

summary_a, summary_b, summary_c = st.columns(3)
with summary_a:
    card("Rows loaded", str(len(hist_df)))
with summary_b:
    card("Completed", str(int((hist_df.get("status") == "COMPLETED").sum()) if "status" in hist_df.columns else 0))
with summary_c:
    card("Validation passes", str(int((hist_df.get("validation_status") == "PASS").sum()) if "validation_status" in hist_df.columns else 0))

preferred_cols = [
    "question", "validation_status", "answer", "created_at", "updated_at",
]
cols = [c for c in preferred_cols if c in hist_df.columns]

display_labels = {
    "question": "Question",
    "validation_status": "Validation",
    "answer": "Answer",
    "created_at": "Created At",
    "updated_at": "Updated At",
}

history_view = hist_df[cols].rename(columns=display_labels)

validation_labels = {
    "PASS": "Passed",
    "FAIL": "Failed",
    "HITL": "Needs Human Review",
    "PENDING": "Pending",
    "NEEDS_CLARIFICATION": "Needs Clarification",
}

if "Validation" in history_view.columns:
    history_view["Validation"] = history_view["Validation"].apply(
        lambda value: validation_labels.get(str(value), str(value).replace("_", " ").title())
    )

for ts_col in ["Created At", "Updated At"]:
    if ts_col in history_view.columns:
        parsed = pd.to_datetime(history_view[ts_col], errors="coerce", utc=True)
        history_view[ts_col] = parsed.apply(
            lambda value: (
                f"{value.strftime('%B')} {value.day}, {value.year} "
                f"{value.hour % 12 or 12}:{value.strftime('%M:%S')} "
                f"{'am' if value.hour < 12 else 'pm'}"
            ) if pd.notna(value) else ""
        )

selection = st.dataframe(
    history_view,
    use_container_width=True,
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
)

selected_rows = selection.get("selection", {}).get("rows", []) if selection else []
if selected_rows:
    selected_idx = int(selected_rows[0])
    qid = str(hist_df.iloc[selected_idx]["question_id"])
    st.session_state["question_id"] = qid
    st.caption(f"Selected question is now active: {qid}")
