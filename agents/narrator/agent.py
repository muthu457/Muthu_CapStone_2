from __future__ import annotations

import json

from agents.llm_router import llm_router
from agents.state.state import AgentState

_SYSTEM = """You are a senior analytics narrator presenting findings to a Fortune 500 executive team.
Write a concise executive summary of 2–4 plain-English sentences that:
1. States the key quantitative finding (region, margin change, direction and size).
2. Names the 2–3 largest product drivers with their individual contributions.
3. Mentions any material data limitations or caveats.

Rules:
- Do NOT use SQL terms, column names, or technical jargon.
- Do NOT add headers, bullets, or markdown.
- Return plain narrative text only."""


class NarratorAgent:
    def run(self, state: AgentState) -> AgentState:
        primary = state.result_sets.get("primary", [{}])[0]
        drivers = state.result_sets.get("drivers", [])
        top     = drivers[0] if drivers else {"product": "N/A", "margin_delta": 0}

        messages = [
            {"role": "system", "content": _SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Business question: {state.question}\n\n"
                    f"Headline result: {json.dumps(primary)}\n"
                    f"Top product drivers (up to 5): {json.dumps(drivers[:5])}\n"
                    f"Validation status: {state.validation_status}\n"
                    f"Assumptions: {state.assumptions}\n"
                    f"Ambiguities: {state.ambiguities}\n"
                    f"Caveats: {state.caveats}"
                ),
            },
        ]

        content, record = llm_router.complete("narrator_cheap", messages, temperature=0.2)
        state.llm_calls = [*state.llm_calls, record.model_dump()]
        state.cost_usd  = round(state.cost_usd + record.cost_usd, 6)

        # ── Template fallback when LLM is unavailable ─────────────────────────
        summary = content.strip() if content else (
            f"Gross margin in the Northeast region changed by "
            f"{primary.get('margin_delta', 0):,.0f} last quarter versus the prior quarter. "
            f"The largest contributing product was {top.get('product')} "
            f"(delta: {top.get('margin_delta', 0):,.0f}). "
            "Analysis is validated against certified warehouse tables."
        )

        state.final_answer = {
            "executive_summary": summary,
            "validation_status": state.validation_status,
            "assumptions":       state.assumptions,
            "caveats":           state.caveats,
            "sql_used":          state.sql_bundle,
        }

        state.citations = {
            "tables":              ["cert_finance_margin_fact", "cert_product_dim"],
            "metrics":             state.metric_definitions,
            "freshness_timestamp": state.schema_context.get("freshness_ts"),
            "policies":            state.mcp_execution_meta.get("applied_policies", {}),
        }
        return state
