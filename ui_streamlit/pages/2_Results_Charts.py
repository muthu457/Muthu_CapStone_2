from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui_streamlit.common import api_get_ui, require_question_id
from ui_streamlit.theme import apply_theme, card, chart_panel_header, divider, header_bar, plotly_template, theme_palette

st.set_page_config(page_title="Results & Charts", page_icon="📊", layout="wide")
apply_theme()

header_bar("📊 Results and Charts", "Validated analytics output with trust signals, chart-ready data, and structured evidence.")
qid = require_question_id()

r = api_get_ui(f"/v1/questions/{qid}/result", "Loading latest result...")
if not r.ok:
    st.warning(r.text)
    st.stop()

data = r.json()
summary = data["final_answer"].get("executive_summary", "")
palette = theme_palette()

card("Citations", str(len(data.get("citations", {}).get("tables", []))))

st.markdown("### Executive summary")
st.write(summary or "No summary available.")
divider()

primary = pd.DataFrame(data["result_sets"].get("primary", []))
drivers = pd.DataFrame(data["result_sets"].get("drivers", []))
trend = pd.DataFrame(data["result_sets"].get("trend", []))

# Build a robust plotting table: if drivers are missing, derive a fallback row
# from primary so chart/table are never blank for simple aggregate questions.
plot_df = drivers.copy()
if plot_df.empty and not primary.empty:
    first = primary.iloc[0].to_dict()
    if "metric_value" in first:
        plot_df = pd.DataFrame([
            {"product": "All Products", "margin_delta": first.get("metric_value", 0)}
        ])
    elif "margin_delta" in first:
        plot_df = pd.DataFrame([
            {"product": first.get("region", "All"), "margin_delta": first.get("margin_delta", 0)}
        ])

k1, k2 = st.columns(2)
if not primary.empty:
    first = primary.iloc[0].to_dict()
    if "margin_delta" in first:
        k1.metric("Margin Delta", f"{first.get('margin_delta', 0):,}")
    elif "metric_value" in first:
        k1.metric("Metric Value", f"{first.get('metric_value', 0):,}")
    else:
        # Fallback: show first numeric-looking field if present
        shown = False
        for col in primary.columns:
            val = first.get(col)
            if isinstance(val, (int, float)):
                k1.metric(col.replace("_", " ").title(), f"{val:,}")
                shown = True
                break
        if not shown:
            k1.metric("Metric", "n/a")
if not plot_df.empty:
    k2.metric("Top Driver", str(plot_df.iloc[0].get("product", "n/a")))

# ── Trust panel ───────────────────────────────────────────────────────────────
checks = data.get("validation_checks", [])
pass_count = sum(1 for c in checks if c.get("status") == "PASS")
total_checks = len(checks)
trust_label = "✅ Trusted" if data.get("validation_status") == "PASS" else "⚠️ Needs review"

meta = data.get("mcp_execution_meta", {})
runtime_ms = int(meta.get("runtime_ms", 0) or 0)
row_count = int(meta.get("row_count", 0) or 0)

t1, t2, t3 = st.columns(3)
t1.metric("Trust", trust_label)

if runtime_ms:
    st.caption(f"MCP runtime: {runtime_ms} ms")

citations = data.get("citations", {})
tabs = st.tabs(["📈 Charts", "🧾 Data", "🔒 Trust Details"])

with tabs[0]:
    chart_panel_header("Visualization", "Switch between contribution, trend, and tabular perspectives")
    chart_type = st.selectbox(
        "Chart switcher",
        ["Waterfall (bar proxy)", "Bar", "Line", "Table"],
        help="Switch between contribution, trend, and tabular views.",
    )
    if chart_type in ["Waterfall (bar proxy)", "Bar"] and not plot_df.empty and {"product", "margin_delta"}.issubset(plot_df.columns):
        fig = px.bar(plot_df, x="product", y="margin_delta", title="Product margin contribution")
        fig.update_layout(template=plotly_template(), paper_bgcolor=palette["card_bg"], plot_bgcolor=palette["card_bg"], font=dict(color=palette["text"]))
        st.plotly_chart(fig, use_container_width=True)
    elif chart_type == "Line" and not trend.empty:
        fig = px.line(trend, x="month", y="margin", title="Margin trend")
        fig.update_layout(template=plotly_template(), paper_bgcolor=palette["card_bg"], plot_bgcolor=palette["card_bg"], font=dict(color=palette["text"]))
        st.plotly_chart(fig, use_container_width=True)
    elif chart_type == "Table":
        st.info("Table view selected. See Data tab for full rows.")
    else:
        st.info("No chartable rows for this view. See Data tab for available rows.")

with tabs[1]:
    st.markdown("#### Data table")
    if not plot_df.empty:
        st.dataframe(plot_df, use_container_width=True)
    elif not primary.empty:
        st.dataframe(primary, use_container_width=True)
    elif not trend.empty:
        st.dataframe(trend, use_container_width=True)
    else:
        st.info("No rows returned for this question.")

with tabs[2]:
    st.markdown("#### Why this answer is trustworthy")
    st.write({
        "checks_passed": f"{pass_count}/{total_checks}" if total_checks else "n/a",
        "runtime_ms": runtime_ms,
        "rows": row_count,
    })
    if citations:
        with st.expander("Sources and policy context", expanded=True):
            st.write({
                "tables": citations.get("tables", []),
                "freshness": citations.get("freshness_timestamp", ""),
                "policies": citations.get("policies", {}),
            })
