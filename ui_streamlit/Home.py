from __future__ import annotations

import time

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
from ui_streamlit.common import api_get, api_get_ui, api_post_ui
from ui_streamlit.theme import apply_density_mode, apply_theme, card, chart_panel_header, divider, end_section_shell, header_bar, is_compact_nav, plotly_template, section_shell, theme_palette

st.set_page_config(page_title="Talk-to-Your-Data", page_icon="📊", layout="wide")
apply_theme()

CHART_COLORS = {
    "indigo": "#4F46E5",
    "blue": "#2563EB",
    "cyan": "#06B6D4",
    "teal": "#14B8A6",
    "rose": "#F43F5E",
    "slate": "#334155",
}


def _style_figure(fig: go.Figure) -> go.Figure:
    palette = theme_palette()
    fig.update_layout(
        template=plotly_template(),
        paper_bgcolor=palette["card_bg"],
        plot_bgcolor=palette["card_bg"],
        margin=dict(l=18, r=18, t=52, b=18),
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color=palette["text"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=palette["line"])
    fig.update_yaxes(showgrid=True, gridcolor=palette["grid"], zeroline=False, linecolor=palette["line"])
    return fig

header_bar(
    "📊 Talk-to-Your-Data Insight Agent",
    "Governed analytics dashboard with validation-aware answers and trust signals.",
)

divider()
st.markdown(" ")

compact_density = is_compact_nav()
apply_density_mode(compact_density)

if "question_id" not in st.session_state:
    st.session_state["question_id"] = ""

if "last_status" not in st.session_state:
    st.session_state["last_status"] = ""

section_shell("Ask a business analytics question", "Describe metric + period + dimension to get cleaner, validated answers.")

ops_left, ops_mid, ops_right = st.columns([1.1, 1.1, 2.2])
with ops_left:
    auto_refresh = st.toggle("Auto refresh", value=True, help="Poll status after submit")
with ops_mid:
    st.caption("Layout")
    st.markdown(f"**{'Compact' if compact_density else 'Comfort'}**")
with ops_right:
    active_question = st.session_state.get("question_id") or "No active question"
    st.caption(f"Workspace ready • {active_question}")

question = st.text_area(
    "Question",
    value="Why did margin drop in the Northeast last quarter, and which products drove it?",
    height=110,
    label_visibility="collapsed",
    help="Include metric + period + dimension for the best answer quality.",
)

submit_col, spacer_col = st.columns([1, 4.4])
with submit_col:
    submitted = st.button("Ask", type="primary", use_container_width=True, help="Submit your analytics question")
with spacer_col:
    st.caption("Use Ask to run your question.")

guidance_left, guidance_mid, guidance_right = st.columns(3)
with guidance_left:
    card("Question format", "Metric + period + dimension")
with guidance_mid:
    card("Validation", "Automated checks before trust")
with guidance_right:
    card("Recommended", "Revenue by region last quarter")

end_section_shell()


def _poll_until_terminal(question_id: str, max_seconds: int = 25) -> str:
    status_box = st.empty()
    progress = st.progress(0)
    final_status = "RUNNING"
    for i in range(max_seconds):
        resp = api_get(f"/v1/questions/{question_id}/status")
        if not resp.ok:
            status_box.warning("Could not read current run status.")
            break
        payload = resp.json()
        final_status = payload.get("status", "RUNNING")
        status_box.info(
            f"Processing… step={payload.get('current_step', '')}, retry={payload.get('retry_count', 0)}"
        )
        progress.progress(min(int(((i + 1) / max_seconds) * 100), 100))
        if final_status in {"COMPLETED", "FAILED", "HITL", "NEEDS_CLARIFICATION"}:
            break
        time.sleep(1)
    return final_status


if submitted:
    try:
        res = api_post_ui("/v1/questions/ask", {"question": question}, "Submitting question...")
        if not res.ok:
            st.error(res.text)
        else:
            body = res.json()
            st.session_state["question_id"] = body["question_id"]
            st.success(f"Submitted: {body['question_id']}")
            if auto_refresh:
                st.session_state["last_status"] = _poll_until_terminal(body["question_id"])
    except requests.exceptions.ConnectionError:
        st.error("Backend is unreachable on port 8000. Please restart backend service.")

qid = st.session_state.get("question_id", "")

if not qid:
    st.info("Ask a question to see results here.")
    st.stop()

with st.spinner("Loading latest run details..."):
    status_resp = api_get(f"/v1/questions/{qid}/status")
    sp = status_resp.json() if status_resp.ok else {}
    validation_resp = api_get(f"/v1/questions/{qid}/validation")
    validation_status = validation_resp.json().get("validation_status", "PENDING") if validation_resp.ok else "PENDING"
    result_resp = api_get(f"/v1/questions/{qid}/result")
    data = result_resp.json() if result_resp.ok else {}

if status_resp.ok:
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Question", qid)
        c2.metric("Run Status", sp.get("status", "RUNNING"))
        c3.metric("Current Step", sp.get("current_step", ""))
        c4.metric("Retry", int(sp.get("retry_count", 0) or 0))
    st.markdown(" ")

if validation_status == "NEEDS_CLARIFICATION":
    with st.container(border=True):
        st.warning(
            "⚠️ I could not map this request to analytics. "
            "Please ask a data question with a metric, time period, or dimension "
            "(for example: revenue by region last quarter)."
        )
        with st.expander("How to ask better questions", expanded=True):
            st.write(
                "Try: 'Revenue by region last quarter', 'Top products by margin delta in Northeast', "
                "or 'Month-over-month margin trend for Consumer business unit'."
            )
    st.stop()

if validation_status in {"FAIL", "HITL"}:
    with st.container(border=True):
        st.warning(
            "⚠️ I understood the request, but validation did not pass yet. "
            "Please review and refine your question for a trustworthy answer."
        )

primary = pd.DataFrame(data.get("result_sets", {}).get("primary", []))
drivers = pd.DataFrame(data.get("result_sets", {}).get("drivers", []))
trend = pd.DataFrame(data.get("result_sets", {}).get("trend", []))

with st.container(border=True):
    st.markdown("#### Executive summary")
    if result_resp.ok:
        st.write(data.get("final_answer", {}).get("executive_summary", "No summary available."))
    else:
        st.info("Final validated answer is not available yet.")

with st.container(border=True):
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Validation", data.get("validation_status", validation_status))
    k2.metric("Rows", int(data.get("mcp_execution_meta", {}).get("row_count", 0) or 0))
    k3.metric("Latency (ms)", int(data.get("latency_ms", 0) or 0))
    k4.metric("Cost (USD)", f"{float(data.get('cost_usd', 0.0) or 0.0):.4f}")

st.markdown(" ")
divider()

tabs = st.tabs(["📈 Overview", "📊 Charts", "🗂 Data", "✅ Validation"])

with tabs[0]:
    left, right = st.columns([1.4, 1])
    with left:
        with st.container(border=True):
            chart_panel_header("Run summary", "Execution state, current step, and retry details")
            st.write({
                "question_id": qid,
                "status": sp.get("status", "RUNNING") if sp else "RUNNING",
                "step": sp.get("current_step", "") if sp else "",
                "retry_count": int(sp.get("retry_count", 0) or 0) if sp else 0,
            })
    with right:
        with st.container(border=True):
            chart_panel_header("Quick guidance", "Prompt structure that produces strongest answers")
            st.caption("Better prompt format: metric + time + dimension")
            st.write("Example: 'Revenue trend by region for the last quarter'.")

with tabs[1]:
    c_left, c_right = st.columns(2)
    with c_left:
        with st.container(border=True):
            chart_panel_header("Driver contribution", "Top product-level margin impact")
            if not drivers.empty and {"product", "margin_delta"}.issubset(drivers.columns):
                fig = px.bar(
                    drivers,
                    x="product",
                    y="margin_delta",
                    title="Driver contribution",
                    color="margin_delta",
                    color_continuous_scale=[
                        "#E2E8F0",
                        "#A5B4FC",
                        CHART_COLORS["indigo"],
                    ],
                )
                fig.add_hline(y=0, line_width=1, line_dash="dot", line_color="#94a3b8")
                fig.update_traces(marker_line_color="#cbd5e1", marker_line_width=0.6)
                fig = _style_figure(fig)
                st.plotly_chart(fig, use_container_width=True)
            elif not primary.empty:
                st.dataframe(primary, use_container_width=True, height=300)
            else:
                st.info("No chartable data available.")

    with c_right:
        with st.container(border=True):
            chart_panel_header("Margin trend", "Time series across selected period")
            if not trend.empty and {"month", "margin"}.issubset(trend.columns):
                fig = px.line(
                    trend,
                    x="month",
                    y="margin",
                    title="Margin trend",
                    markers=True,
                    color_discrete_sequence=[CHART_COLORS["blue"]],
                )
                fig.update_traces(line=dict(width=2.4), marker=dict(size=7, color=CHART_COLORS["blue"]))
                fig = _style_figure(fig)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Trend data is not available for this run.")

with tabs[2]:
    with st.container(border=True):
        with st.expander("Primary rows", expanded=True):
            st.dataframe(primary, use_container_width=True) if not primary.empty else st.info("No rows")
        with st.expander("Driver rows"):
            st.dataframe(drivers, use_container_width=True) if not drivers.empty else st.info("No rows")
        with st.expander("Trend rows"):
            st.dataframe(trend, use_container_width=True) if not trend.empty else st.info("No rows")

with tabs[3]:
    with st.container(border=True):
        if validation_resp.ok:
            vp = validation_resp.json()
            t1, t2 = st.columns(2)
            t1.metric("Validation Status", vp.get("validation_status", "PENDING"))
            t2.metric("Retry Count", int(vp.get("retry_count", 0) or 0))

            checks = pd.DataFrame(vp.get("checks", []))
            with st.expander("Validation checks", expanded=True):
                if not checks.empty:
                    st.dataframe(checks, use_container_width=True)
                else:
                    st.info("No validation checks available.")
        else:
            st.info("Validation details are not available yet.")
