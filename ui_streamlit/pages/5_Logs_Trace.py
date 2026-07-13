from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st
from ui_streamlit.common import api_get, require_question_id
from ui_streamlit.theme import apply_theme

st.set_page_config(page_title="Logs & Trace", page_icon="📋", layout="wide")
apply_theme()

st.title("📋 Logs and Trace")
qid = require_question_id()

# Fetch data with loading spinner
with st.spinner("Loading trace data..."):
    status = api_get(f"/v1/questions/{qid}/status")
    trace = api_get(f"/v1/questions/{qid}/trace")

if status.ok:
    st.subheader("Current Status")
    sp = status.json()
    col1, col2, col3 = st.columns(3)
    col1.metric("Status", sp.get("status", "RUNNING"))
    col2.metric("Current Step", sp.get("current_step", "—"))
    col3.metric("Retry Count", int(sp.get("retry_count", 0) or 0))

if trace.ok:
    t = trace.json()
    st.subheader("Runtime Overview")
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Cost (USD)", f"${float(t.get('cost_usd', 0.0) or 0.0):.6f}")
    c2.metric("End-to-end Latency", f"{int(t.get('latency_ms', 0) or 0):,} ms")
    c3.metric("Agents Executed", len(t.get("agents_executed", [])))

    langsmith_url = t.get('langsmith_run_url')
    if langsmith_url:
        st.markdown(f"**[View in LangSmith]({langsmith_url})**")

    tabs = st.tabs(["🧠 Agents", "🤖 LLM Calls", "🧮 SQL + MCP", "🔁 Retry + Audit"])

    with tabs[0]:
        st.markdown("#### Agent Execution Order")
        agent_steps = t.get("agents_executed", [])
        if agent_steps:
            st.write({"agents_executed": agent_steps})
        else:
            st.info("No agent-step timeline available.")

        st.markdown("#### Per-Agent Duration")
        durations = t.get("agent_durations", [])
        if durations:
            ddf = pd.DataFrame(durations)
            ddf["start_time"] = pd.to_datetime(ddf["start_ts_ms"], unit="ms", utc=True)
            ddf["end_time"] = pd.to_datetime(ddf["end_ts_ms"], unit="ms", utc=True)

            fig = px.timeline(
                ddf,
                x_start="start_time",
                x_end="end_time",
                y="agent",
                color="agent",
                hover_data=["duration_ms"],
                title="Agent Timeline (Gantt View)",
            )
            fig.update_yaxes(autorange="reversed")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(
                ddf[["agent", "duration_ms", "start_time", "end_time"]],
                use_container_width=True,
            )
        else:
            st.info("No per-agent duration data available.")

        with st.expander("Raw Timeline Events"):
            st.json(t.get("timeline_events", []))

        st.markdown("#### Model Routing")
        routing = t.get("model_routing", {})
        if routing:
            st.json(routing)
        else:
            st.info("No model routing data available.")

    with tabs[1]:
        st.markdown("#### LLM Call Log")
        llm_calls = t.get("llm_calls", [])
        if llm_calls:
            df = pd.DataFrame(llm_calls)
            display_cols = [
                c for c in [
                    "agent", "model", "success", "prompt_tokens",
                    "completion_tokens", "cost_usd", "latency_ms", "error"
                ] if c in df.columns
            ]
            if display_cols:
                st.dataframe(df[display_cols], use_container_width=True)
            else:
                st.dataframe(df, use_container_width=True)
            with st.expander("View Raw JSON"):
                st.json(llm_calls)
        else:
            st.info("No LLM calls recorded.")

    with tabs[2]:
        st.markdown("#### SQL Queries")
        sql_bundle = t.get("sql_bundle", {})
        if sql_bundle:
            for name, sql in sql_bundle.items():
                with st.expander(f"Query: {name}", expanded=(name == "primary")):
                    st.code(sql, language="sql")
        else:
            st.info("No SQL queries found.")

        st.markdown("#### SQL Safety Checks")
        safety = t.get("sql_safety", {})
        if safety:
            st.json(safety)
        else:
            st.info("No safety validation data.")

        st.markdown("#### MCP Execution")
        mcp_meta = t.get("mcp_execution_meta", {})
        if mcp_meta:
            st.json(mcp_meta)
        else:
            st.info("No MCP execution data.")

    with tabs[3]:
        st.markdown("#### Retry History")
        retry_history = t.get("retry_history", [])
        if retry_history:
            st.json(retry_history)
        else:
            st.info("No retries occurred.")

        st.markdown("#### Audit Metadata")
        audit = t.get("audit_metadata", {})
        if audit:
            st.json(audit)
        else:
            st.info("No audit data available.")
