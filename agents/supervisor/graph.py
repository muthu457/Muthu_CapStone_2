from __future__ import annotations
"""
Supervisor Graph – true LangGraph StateGraph with LangSmith trace emission.

Flow:
    START → planner → sql → mcp_execute → validator
                               ↑  (retry loop while retry_count < MAX_RETRIES)
    validator → [PASS]               → viz → narrator → END
    validator → [FAIL + retries left] → sql
    validator → [FAIL + exhausted]    → hitl → END
    sql       → [policy FAIL]         → END  (immediate block, no execution)

LangSmith tracing is enabled automatically when the environment variables
LANGSMITH_TRACING=true and LANGSMITH_API_KEY are set.  The run_id assigned
here is the canonical trace ID stored in AgentState.trace_id.
"""
import os
import time
import uuid
from typing import Any, Callable, Dict, Optional

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from agents.narrator.agent import NarratorAgent
from agents.planner.agent import PlannerAgent
from agents.sql.agent import SQLAgent
from agents.state.state import AgentState
from agents.validator.agent import ValidatorAgent
from agents.viz.agent import VisualizationAgent
from mcp_client.tools.sql_execute import execute_readonly_sql

# ── Agent singletons (one per process) ───────────────────────────────────────
_planner   = PlannerAgent()
_sql_agent = SQLAgent()
_validator = ValidatorAgent()
_viz       = VisualizationAgent()
_narrator  = NarratorAgent()

MAX_RETRIES: int = int(os.getenv("MAX_AGENT_RETRIES", "2"))

# ── Fields excluded from SSE payloads (too large / not JSON-serialisable) ────
_SSE_SKIP = frozenset(
    {"result_sets", "sql_bundle", "schema_context", "metric_definitions", "llm_calls"}
)


# ─────────────────────────────────────────────────────────────────────────────
# Node functions
# Each node receives the current AgentState, delegates to the agent singleton
# (which mutates state in-place), then returns a dict of only the changed
# fields.  LangGraph merges these into its internal state via model_copy.
# ─────────────────────────────────────────────────────────────────────────────

def planner_node(state: AgentState) -> Dict[str, Any]:
    """Decomposes the question into a structured analysis plan via LLM."""
    _planner.run(state)
    return {
        "plan":        state.plan,
        "ambiguities": state.ambiguities,
        "assumptions": state.assumptions,
        "llm_calls":   state.llm_calls,
        "cost_usd":    state.cost_usd,
    }


def sql_node(state: AgentState) -> Dict[str, Any]:
    """Generates governed SQL from the plan and schema context via LLM."""
    _sql_agent.run(state)
    return {
        "sql_bundle":         state.sql_bundle,
        "sql_safety":         state.sql_safety,
        "schema_context":     state.schema_context,
        "metric_definitions": state.metric_definitions,
        "audit_metadata":     state.audit_metadata,
        "validation_status":  state.validation_status,
        "final_answer":       state.final_answer,
        "caveats":            state.caveats,
        "llm_calls":          state.llm_calls,
        "cost_usd":           state.cost_usd,
    }


def mcp_node(state: AgentState) -> Dict[str, Any]:
    """Executes all SQL queries through the governed MCP read-only layer."""
    result_sets: Dict[str, Any] = {}
    total_runtime = 0
    total_rows    = 0
    meta: Dict[str, Any] = {}

    for name, sql in state.sql_bundle.items():
        result = execute_readonly_sql(
            sql, state.user_context.model_dump(), query_name=name
        )
        result_sets[name]  = result["rows"]
        total_runtime     += result["runtime_ms"]
        total_rows        += result["row_count"]
        meta = {
            "runtime_ms":       total_runtime,
            "row_count":        total_rows,
            "applied_policies": result["applied_policies"],
            "provenance":       result["provenance"],
        }

    return {"result_sets": result_sets, "mcp_execution_meta": meta}


def validator_node(state: AgentState) -> Dict[str, Any]:
    """
    Independently reconciles numbers via deterministic arithmetic.
    Increments retry_count when validation fails so the conditional
    edge can decide between retry-to-sql and escalation-to-hitl.
    """
    _validator.run(state)
    new_retry = state.retry_count + (1 if state.validation_status == "FAIL" else 0)
    return {
        "validation_checks": state.validation_checks,
        "validation_status": state.validation_status,
        "retry_count":       new_retry,
        "retry_history":     state.retry_history,
        "llm_calls":         state.llm_calls,
        "cost_usd":          state.cost_usd,
    }


def viz_node(state: AgentState) -> Dict[str, Any]:
    """Selects chart types and produces visualization metadata."""
    _viz.run(state)
    return {
        "viz_metadata": state.viz_metadata,
        "llm_calls": state.llm_calls,
        "cost_usd": state.cost_usd,
    }


def narrator_node(state: AgentState) -> Dict[str, Any]:
    """Generates plain-language narrative with citations via LLM."""
    _narrator.run(state)
    return {
        "final_answer": state.final_answer,
        "citations":    state.citations,
        "llm_calls":    state.llm_calls,
        "cost_usd":     state.cost_usd,
    }


def hitl_node(state: AgentState) -> Dict[str, Any]:
    """Terminal node: marks run as requiring human review."""
    return {"validation_status": "HITL"}


# ─────────────────────────────────────────────────────────────────────────────
# Routing functions  (called by LangGraph after node updates are merged)
# ─────────────────────────────────────────────────────────────────────────────

def route_after_sql(state: AgentState) -> str:
    """Block on FAIL, but move NEEDS_CLARIFICATION into HITL review."""
    if state.validation_status == "FAIL":
        return END
    if state.validation_status == "NEEDS_CLARIFICATION":
        return "hitl"
    return "mcp_execute"


def route_after_validation(state: AgentState) -> str:
    """
    PASS  → proceed to visualization.
    FAIL  → retry SQL if budget remains, else escalate to HITL.
    NEEDS_CLARIFICATION → escalate directly to HITL.
    Note: retry_count was already incremented inside validator_node.
    """
    if state.validation_status == "PASS":
        return "viz"
    if state.validation_status == "NEEDS_CLARIFICATION":
        return "hitl"
    if state.retry_count < MAX_RETRIES:
        return "sql"
    return "hitl"


# ─────────────────────────────────────────────────────────────────────────────
# Graph compilation  (happens once at module import)
# ─────────────────────────────────────────────────────────────────────────────

def _build_graph():
    builder = StateGraph(AgentState)

    builder.add_node("planner",     planner_node)
    builder.add_node("sql",         sql_node)
    builder.add_node("mcp_execute", mcp_node)
    builder.add_node("validator",   validator_node)
    builder.add_node("viz",         viz_node)
    builder.add_node("narrator",    narrator_node)
    builder.add_node("hitl",        hitl_node)

    # Entry
    builder.set_entry_point("planner")

    # Linear edges
    builder.add_edge("planner",     "sql")
    builder.add_edge("mcp_execute", "validator")
    builder.add_edge("viz",         "narrator")
    builder.add_edge("narrator",    END)
    builder.add_edge("hitl",        END)

    # Conditional edges (routing functions use merged state)
    builder.add_conditional_edges("sql",       route_after_sql)        # → mcp_execute | END
    builder.add_conditional_edges("validator", route_after_validation)  # → viz | sql | hitl

    return builder.compile()


_compiled_graph = _build_graph()


# ─────────────────────────────────────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────────────────────────────────────

class SupervisorGraph:
    """
    Thin wrapper around the compiled LangGraph that:
    • Assigns a deterministic UUID as both the LangSmith run_id and trace_id
    • Propagates metadata via RunnableConfig so LangSmith auto-captures all nodes
    • Streams node-level update events to the SSE fan-out bus
    • Returns a fully typed AgentState
    """

    def __init__(self, max_retries: int = MAX_RETRIES) -> None:
        self.max_retries = max_retries

    def run(
        self,
        state: AgentState,
        event_cb: Optional[Callable[[dict], None]] = None,
    ) -> AgentState:
        start_ts = time.time()
        run_id   = uuid.uuid4()
        project  = os.getenv("LANGSMITH_PROJECT", "talk-to-data-capstone")

        # ── LangSmith: RunnableConfig with deterministic run_id ───────────────
        # When LANGSMITH_TRACING=true + LANGSMITH_API_KEY are set, LangGraph
        # automatically emits a trace for every node under this run_id.
        config = RunnableConfig(
            run_id=run_id,
            tags=["track-b", state.user_context.domain],
            metadata={
                "question_id":  state.question_id,
                "user_id_hash": hash(state.user_context.user_id) & 0xFFFF,
                "domain":       state.user_context.domain,
                "project":      project,
            },
        )

        state.trace_id          = str(run_id)
        state.langsmith_run_url = (
            f"https://smith.langchain.com/o/default/projects/p/{project}/runs/{run_id}"
        )

        initial_dict: Dict[str, Any] = state.model_dump()
        accumulated:  Dict[str, Any] = {}

        try:
            # ── stream(mode="updates") → one chunk per node, partial dict ─────
            for chunk in _compiled_graph.stream(
                initial_dict,
                config=config,
                stream_mode="updates",
            ):
                for node_name, node_updates in chunk.items():
                    if node_name in (END, "__end__"):
                        continue
                    accumulated.update(node_updates)
                    if event_cb:
                        # Strip large fields from SSE payloads
                        event_cb({
                            "step": node_name,
                            "data": {
                                k: v for k, v in node_updates.items()
                                if k not in _SSE_SKIP
                            },
                        })

        except Exception as exc:
            if event_cb:
                event_cb({"step": "error", "data": {"error": str(exc)[:256]}})
            raise

        # ── Reconstruct fully typed state from initial + all node updates ─────
        merged = {**initial_dict, **accumulated}
        final  = AgentState.model_validate(merged)
        final.trace_id          = state.trace_id
        final.langsmith_run_url = state.langsmith_run_url
        final.latency_ms        = int((time.time() - start_ts) * 1000)

        if event_cb:
            event_cb({
                "step": "completed",
                "data": {
                    "validation_status": final.validation_status,
                    "cost_usd":          final.cost_usd,
                    "latency_ms":        final.latency_ms,
                    "retry_count":       final.retry_count,
                    "trace_id":          final.trace_id,
                },
            })

        return final
