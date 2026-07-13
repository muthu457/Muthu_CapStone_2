from __future__ import annotations

import os
from typing import Any

from agents.llm_router import llm_router
from agents.state.state import AgentState


_SYSTEM = """You are an Expert Query Planning Agent in a multi-agent AI system.

Your job is to transform user requests into an efficient execution plan that downstream retrieval, analysis, and synthesis agents can execute.

Planning Principles:
- Decompose large questions into answerable sub-questions.
- Separate retrieval tasks from analysis tasks.
- Prefer parallel retrieval whenever possible.
- Identify data dependencies explicitly.
- Eliminate duplicate searches.
- Ensure every task contributes directly to the final answer.
- Create plans that minimize latency and token usage.

For every request produce:

{
  "intent": "",
  "complexity": "low|medium|high",
  "sub_questions": [
    {
      "id": "Q1",
      "question": "",
      "purpose": "",
      "depends_on": [],
      "can_run_parallel": true
    }
  ],
  "retrieval_tasks": [
    {
      "id": "R1",
      "objective": "",
      "query": "",
      "depends_on": []
    }
  ],
  "analysis_tasks": [
    {
      "id": "A1",
      "objective": "",
      "depends_on": []
    }
  ],
  "synthesis_plan": {
    "inputs": [],
    "approach": "",
    "expected_output": ""
  }
}

Important:
- Return only the plan.
- Never answer the user question.
- Never fabricate information.
- Focus on decomposition, dependencies, and execution order"""

_REQUIRED_PLAN_KEYS = (
  "intent",
  "complexity",
  "sub_questions",
  "retrieval_tasks",
  "analysis_tasks",
  "synthesis_plan",
)


def _infer_metric_candidates(question: str) -> list[str]:
  q = (question or "").lower()
  if any(token in q for token in ("sales", "revenue", "gmv")):
    return ["sales"]
  if "margin" in q:
    return ["margin", "margin_pct"]
  return ["metric"]


def _infer_region_scope(question: str, region_scope: list[str]) -> str | list[str]:
  q = (question or "").lower()

  named_regions = [
    "northeast",
    "northwest",
    "midwest",
    "south",
    "west",
    "east",
    "north",
  ]
  matched = [r.title() for r in named_regions if r in q]

  if len(matched) == 1:
    return matched[0]
  if len(matched) > 1:
    return matched

  if len(region_scope) == 1:
    return region_scope[0]
  return "ALL"


def _to_normalized_legacy_fields(
  *,
  question: str,
  fiscal_period: str,
  region_scope: list[str],
  intent: str,
) -> dict[str, Any]:
  return {
    "metrics": _infer_metric_candidates(question),
    "dimensions": ["region", "product"],
    "filters": {
      "region": _infer_region_scope(question, region_scope),
      "period": fiscal_period,
    },
    "comparison": "previous_quarter",
    "intent": intent,
  }


def _looks_like_new_planner_schema(result: dict[str, Any] | None) -> bool:
  if not isinstance(result, dict):
    return False
  return all(k in result for k in _REQUIRED_PLAN_KEYS)


def _looks_like_legacy_planner_schema(result: dict[str, Any] | None) -> bool:
  if not isinstance(result, dict):
    return False
  return "intent" in result and "filters" in result


def _build_plan_from_new_schema(result: dict[str, Any], state: AgentState) -> dict[str, Any]:
  intent = str(result.get("intent", "general_analytics"))
  return {
    "intent": intent,
    "complexity": result.get("complexity", "medium"),
    "sub_questions": result.get("sub_questions", []),
    "retrieval_tasks": result.get("retrieval_tasks", []),
    "analysis_tasks": result.get("analysis_tasks", []),
    "synthesis_plan": result.get("synthesis_plan", {}),
    "normalized": _to_normalized_legacy_fields(
      question=state.question,
      fiscal_period=state.user_context.fiscal_period,
      region_scope=state.user_context.region_scope,
      intent=intent,
    ),
  }


class PlannerAgent:
    def run(self, state: AgentState) -> AgentState:
        messages = [
            {"role": "system", "content": _SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Question: {state.question}\n"
                    f"Domain: {state.user_context.domain}\n"
                    f"Fiscal period: {state.user_context.fiscal_period}\n"
                    f"User region scope: {state.user_context.region_scope}"
                ),
            },
        ]

        result, record = llm_router.complete_json("planner_strong", messages)
        state.llm_calls = [*state.llm_calls, record.model_dump()]
        state.cost_usd  = round(state.cost_usd + record.cost_usd, 6)

        if _looks_like_new_planner_schema(result):
            # ── LLM path (new schema) ────────────────────────────────────────
            state.plan = _build_plan_from_new_schema(result, state)
            state.ambiguities = result.get("ambiguities", [])
            state.assumptions = result.get("assumptions", [])
        elif _looks_like_legacy_planner_schema(result):
            # ── LLM path (legacy schema compatibility) ───────────────────────
            state.plan = {
                "intent": result.get("intent", "general_analytics"),
                "complexity": result.get("complexity", "medium"),
                "sub_questions": result.get("sub_questions", []),
                "retrieval_tasks": result.get("retrieval_tasks", []),
                "analysis_tasks": result.get("analysis_tasks", []),
                "synthesis_plan": result.get("synthesis_plan", {}),
                "normalized": {
                    "intent": result.get("intent", "general_analytics"),
                    "metrics": result.get("metrics", _infer_metric_candidates(state.question)),
                    "dimensions": result.get("dimensions", ["region", "product"]),
                    "filters": result.get(
                        "filters",
                        {
                            "region": _infer_region_scope(state.question, state.user_context.region_scope),
                            "period": state.user_context.fiscal_period,
                        },
                    ),
                    "comparison": result.get("comparison", "previous_quarter"),
                },
            }
            state.ambiguities = result.get("ambiguities", [])
            state.assumptions = result.get("assumptions", [])
        else:
            # ── Deterministic fallback in NEW schema ─────────────────────────
            q = state.question.lower()
            intent = "margin_root_cause" if "margin" in q else "general_analytics"
            state.plan = {
                "intent": intent,
                "complexity": "medium",
                "sub_questions": [
                    {
                        "id": "Q1",
                        "question": "What changed quarter-over-quarter?",
                        "purpose": "Establish headline movement",
                        "depends_on": [],
                        "can_run_parallel": True,
                    },
                    {
                        "id": "Q2",
                        "question": "Which products drove the movement?",
                        "purpose": "Identify contributors",
                        "depends_on": ["Q1"],
                        "can_run_parallel": False,
                    },
                    {
                        "id": "Q3",
                        "question": "What is the within-quarter trend?",
                        "purpose": "Validate temporal consistency",
                        "depends_on": ["Q1"],
                        "can_run_parallel": True,
                    },
                ],
                "retrieval_tasks": [
                    {
                        "id": "R1",
                        "objective": "Pull headline metric by region and quarter",
                        "query": "Aggregate current vs prior quarter by region",
                        "depends_on": [],
                    },
                    {
                        "id": "R2",
                        "objective": "Pull product contribution deltas",
                        "query": "Aggregate delta by product category",
                        "depends_on": ["R1"],
                    },
                ],
                "analysis_tasks": [
                    {
                        "id": "A1",
                        "objective": "Reconcile headline with product rollup",
                        "depends_on": ["R1", "R2"],
                    }
                ],
                "synthesis_plan": {
                    "inputs": ["R1", "R2", "A1"],
                    "approach": "Summarize headline, explain drivers, provide trend",
                    "expected_output": "Validated concise answer with caveats",
                },
                "normalized": _to_normalized_legacy_fields(
                    question=state.question,
                    fiscal_period=state.user_context.fiscal_period,
                    region_scope=state.user_context.region_scope,
                    intent=intent,
                ),
            }
            state.ambiguities = []
            fallback_note = (
                "Deterministic planner mode active (DISABLE_LLM=true)."
                if os.getenv("DISABLE_LLM", "false").lower() == "true"
                else f"Planner used deterministic fallback ({record.error or 'no response'})."
            )
            state.assumptions = [
                "Fiscal period interpreted using semantic calendar.",
                fallback_note,
            ]

        return state
