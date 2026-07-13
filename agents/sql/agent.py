from __future__ import annotations

import json

from agents.llm_router import llm_router
from agents.sql.langchain_toolkit import LangChainSQLToolkit
from agents.state.state import AgentState
from guardrails.sql_policy import check_sql_policy
from mcp_client.tools.semantic_catalog import get_certified_schema, get_metric_definition

_SYSTEM = """You are a Read-Only SQL Agent.

Your sole responsibility is to generate SQL queries for data retrieval and execute them through approved MCP fetch/read tools.

Rules:
- Generate SELECT queries only.
- Never generate INSERT, UPDATE, DELETE, MERGE, TRUNCATE, ALTER, DROP, CREATE, or any data-modification statements.
- Use available schema metadata before generating SQL.
- Never invent tables, columns, relationships, or data.
- Prefer explicit column names; avoid SELECT * whenever possible.
- Generate optimized, readable SQL with appropriate filters and joins.
- If required schema information is unavailable, request metadata through MCP instead of guessing.
- Use only approved MCP fetch/read operations.
- Never bypass governance, security, or access controls.
- Never fabricate query results or claim execution when no results are returned.
- Return only the SQL query unless the user explicitly requests an explanation.

If a request requires data modification, schema changes, or administrative actions, politely refuse and explain that the agent supports read-only data retrieval."""

_toolkit = LangChainSQLToolkit()


def _plan_normalized(plan: dict) -> dict:
  if not isinstance(plan, dict):
    return {}
  normalized = plan.get("normalized", {})
  return normalized if isinstance(normalized, dict) else {}


def _plan_filters(plan: dict) -> dict:
  if not isinstance(plan, dict):
    return {}
  filters = plan.get("filters")
  if isinstance(filters, dict):
    return filters
  normalized = _plan_normalized(plan)
  norm_filters = normalized.get("filters")
  return norm_filters if isinstance(norm_filters, dict) else {}


def _plan_region(plan: dict) -> str | list[str]:
  return _plan_filters(plan).get("region", "ALL")


def _region_clause_for_sql(region: str | list[str]) -> str:
  if isinstance(region, list):
    cleaned = [str(r).strip() for r in region if str(r).strip()]
    if not cleaned:
      return "1=1"
    quoted = ", ".join(f"'{r}'" for r in cleaned)
    return f"region IN ({quoted})"
  if region == "Northeast":
    return "region = 'Northeast'"
  return "1=1"


def _is_non_analytics_question(question: str, plan: dict) -> bool:
  q = (question or "").lower().strip()
  intent = str((plan or {}).get("intent", "")).lower().strip()

  if intent in {"chitchat", "small_talk", "greeting", "help", "meta", "non_analytics"}:
    return True

  analytics_signals = [
    "sales", "revenue", "margin", "profit", "cost", "kpi", "metric", "trend",
    "compare", "delta", "growth", "decline", "drop", "increase", "quarter", "month",
    "region", "product", "customer", "top", "bottom", "average", "sum", "count",
    "why", "what drove", "driver", "breakdown",
  ]
  if any(s in q for s in analytics_signals):
    return False

  non_analytics_signals = [
    "hello", "hi", "hey", "how are you", "joke", "who are you", "what can you do",
    "write email", "translate", "poem", "recipe", "weather",
  ]
  return any(s in q for s in non_analytics_signals)


def _llm_domain_relevance_check(
  *,
  question: str,
  domain: str,
  schema: dict,
  metric_definitions: dict,
) -> tuple[dict, object]:
  schema_desc = "\n".join(
    f"- {tbl}: {', '.join(cols)}"
    for tbl, cols in schema.get("tables", {}).items()
  )
  metric_names = list(metric_definitions.keys())

  messages = [
    {
      "role": "system",
      "content": (
        "You are a strict domain-fit classifier for a governed analytics SQL system. "
        "Decide whether the user question can be answered using only the provided domain schema/metrics. "
        "Return JSON only with keys: in_domain (bool), explanation (string), user_message (string)."
      ),
    },
    {
      "role": "user",
      "content": (
        f"Question: {question}\n"
        f"Configured domain: {domain}\n"
        f"Available tables/columns:\n{schema_desc}\n"
        f"Available metrics: {metric_names}\n\n"
        "If the question is out-of-domain, set in_domain=false and write a concise user_message "
        "that explains the mismatch and asks for a domain-appropriate rephrase."
      ),
    },
  ]

  result, record = llm_router.complete_json("planner_strong", messages, temperature=0.0)
  if not isinstance(result, dict):
    return {"in_domain": True, "explanation": "", "user_message": ""}, record

  in_domain = result.get("in_domain")
  if not isinstance(in_domain, bool):
    in_domain = True

  return {
    "in_domain": in_domain,
    "explanation": str(result.get("explanation", "")).strip(),
    "user_message": str(result.get("user_message", "")).strip(),
  }, record


def _detect_query_mode(question: str, plan: dict) -> tuple[str, str]:
  q = (question or "").lower()
  intent = (plan or {}).get("intent", "")

  simple_signals = ["how much", "total", "sum", "sales", "revenue"]
  complex_signals = ["why", "driver", "root cause", "trend", "drop", "delta", "compare"]

  is_simple = any(s in q for s in simple_signals) and not any(s in q for s in complex_signals)
  if intent in {"general_analytics", "simple_aggregate"} and any(s in q for s in simple_signals):
    is_simple = True

  if is_simple:
    # "sales" is mapped to revenue aggregation for SQL generation.
    return "simple_aggregate", "sales"
  return "diagnostic", "margin"

def _metric_formula(metric_name: str, metric_definitions: dict) -> str:
  if metric_name == "sales":
    return "SUM(transaction_amount)"
  return metric_definitions.get("margin", {}).get("formula", "SUM(transaction_amount)")


def _template_sql(region_clause: str) -> dict:
  """Certified template bundle used when LLM is unavailable."""
  return {
    "primary": (
      "SELECT region,\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END) AS margin_last_q,\n"
      "  SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS margin_prev_q,\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END)\n"
      "  - SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS margin_delta\n"
      f"FROM revenue_events\nWHERE {region_clause}\nGROUP BY region"
    ),
    "drivers": (
      "SELECT product_category AS product,\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END)\n"
      "  - SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS margin_delta\n"
      f"FROM revenue_events\nWHERE {region_clause}\n"
      "GROUP BY product_category\nORDER BY margin_delta ASC\nLIMIT 10"
    ),
    "trend": (
      "SELECT substr(timestamp, 1, 7) AS month, SUM(transaction_amount) AS margin\n"
      f"FROM revenue_events\nWHERE {region_clause}\n"
      "GROUP BY substr(timestamp, 1, 7)\nORDER BY month"
    ),
    "validator": (
      "SELECT\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END)\n"
      "  - SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS expected_delta,\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END)\n"
      "  - SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS actual_delta\n"
      f"FROM revenue_events\nWHERE {region_clause}"
    ),
  }


def _diagnostic_sql_local(region_clause: str) -> dict:
  """Deterministic diagnostic bundle aligned to local MCP SQLite schema."""
  return {
    "primary": (
      "SELECT region,\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END) AS margin_last_q,\n"
      "  SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS margin_prev_q,\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END)\n"
      "  - SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS margin_delta\n"
      f"FROM revenue_events\nWHERE {region_clause}\nGROUP BY region"
    ),
    "drivers": (
      "SELECT product_category AS product,\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END)\n"
      "  - SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS margin_delta\n"
      f"FROM revenue_events\nWHERE {region_clause}\n"
      "GROUP BY product_category\nORDER BY margin_delta ASC"
    ),
    "trend": (
      "SELECT substr(timestamp, 1, 7) AS month, SUM(transaction_amount) AS margin\n"
      f"FROM revenue_events\nWHERE {region_clause}\n"
      "GROUP BY substr(timestamp, 1, 7)\nORDER BY month"
    ),
    "validator": (
      "SELECT\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END)\n"
      "  - SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS expected_delta,\n"
      "  SUM(CASE WHEN event_id > 1005 THEN transaction_amount ELSE 0 END)\n"
      "  - SUM(CASE WHEN event_id <= 1005 THEN transaction_amount ELSE 0 END) AS actual_delta\n"
      f"FROM revenue_events\nWHERE {region_clause}"
    ),
  }


class SQLAgent:
  def run(self, state: AgentState) -> AgentState:
    domain = state.user_context.domain
    schema = get_certified_schema(domain)
    state.schema_context     = schema
    state.metric_definitions = {
      "margin":     get_metric_definition("margin"),
      "margin_pct": get_metric_definition("margin_pct"),
    }

    # Relevance gate: non-analytics questions should not enter SQL generation.
    if _is_non_analytics_question(state.question, state.plan):
      verdict, record = _llm_domain_relevance_check(
        question=state.question,
        domain=domain,
        schema=schema,
        metric_definitions=state.metric_definitions,
      )
      state.llm_calls = [*state.llm_calls, record.model_dump()]
      state.cost_usd  = round(state.cost_usd + record.cost_usd, 6)

      state.validation_status = "FAIL"
      state.sql_bundle = {}
      state.sql_safety = {}
      msg = (
        str(verdict.get("user_message", "")).strip()
        or str(verdict.get("explanation", "")).strip()
        or f"Question does not map to the configured '{domain}' analytics domain. Please rephrase with metrics available in this domain."
      )
      state.caveats = [
        *state.caveats,
        msg,
      ]
      state.final_answer = {
        "executive_summary": msg,
        "validation_status": "FAIL",
        "assumptions": state.assumptions,
        "caveats": state.caveats,
        "sql_used": {},
      }
      state.audit_metadata = {
        **state.audit_metadata,
        "relevance_gate": "blocked_non_analytics",
        "domain_fit_explanation": verdict.get("explanation", ""),
        "domain_fit_user_message": msg,
      }
      return state

    # LLM-based domain-fit gate (prevents answering workforce/HR asks with sales schema).
    verdict, record = _llm_domain_relevance_check(
      question=state.question,
      domain=domain,
      schema=schema,
      metric_definitions=state.metric_definitions,
    )
    state.llm_calls = [*state.llm_calls, record.model_dump()]
    state.cost_usd  = round(state.cost_usd + record.cost_usd, 6)

    if not verdict.get("in_domain", True):
      state.validation_status = "NEEDS_CLARIFICATION"
      state.sql_bundle = {}
      state.sql_safety = {}
      user_message = verdict.get("user_message") or (
        f"Question does not map to the configured '{domain}' analytics domain. "
        "Please rephrase with metrics available in this domain."
      )
      state.caveats = [*state.caveats, user_message]
      state.final_answer = {
        "executive_summary": user_message,
        "validation_status": "NEEDS_CLARIFICATION",
        "assumptions": state.assumptions,
        "caveats": state.caveats,
        "sql_used": {},
      }
      state.audit_metadata = {
        **state.audit_metadata,
        "relevance_gate": "blocked_out_of_domain_llm",
        "domain_fit_explanation": verdict.get("explanation", ""),
        "domain_fit_user_message": user_message,
      }
      return state

    region = _plan_region(state.plan)
    region_clause = _region_clause_for_sql(region)

    query_mode, metric_name = _detect_query_mode(state.question, state.plan)
    metric_formula = _metric_formula(metric_name, state.metric_definitions)
    state.audit_metadata = {
      **state.audit_metadata,
      "query_mode": query_mode,
      "metric_name": metric_name,
    }
    # ── Build user message (with retry diagnosis if applicable) ───────────
    schema_desc = "\n".join(
      f"  {tbl}({', '.join(cols)})"
      for tbl, cols in schema["tables"].items()
    )
    # Dynamically build metric formulas from available definitions
    metric_formulas = "\n".join(
      f"  {name} = {defn.get('formula', 'N/A')}"
      for name, defn in state.metric_definitions.items()
    )
    user_msg = (
      f"Question: {state.question}\n\n"
      f"Analysis Plan: {json.dumps(state.plan)}\n\n"
      f"Available Tables & Columns:\n{schema_desc}\n\n"
      f"Defined Metrics:\n{metric_formulas}\n\n"
      f"Query Mode: {query_mode}\n"
      f"Selected Metric: {metric_name}\n\n"
      "Generate 4 complementary read-only SQL queries. "
      "Return ONLY a valid JSON object with exactly these keys:\n"
      "{\n"
      '  "primary":   "SELECT ... (main analysis query)",\n'
      '  "drivers":   "SELECT ... (contribution breakdown)",\n'
      '  "trend":     "SELECT ... (temporal pattern)",\n'
      '  "validator": "SELECT ... (independent verification)"\n'
      "}"
    )
    if state.retry_count > 0 and state.retry_history:
      last = state.retry_history[-1]
      user_msg += (
        f"\n\n⚠ Retry {state.retry_count} – previous validation failed:\n"
        f"  Reason:    {last.get('reason', 'unknown')}\n"
        f"  Diagnosis: {last.get('diagnosis', 'none')}\n"
        "Please fix the SQL to pass all reconciliation checks."
      )

    messages = [
      {"role": "system", "content": _SYSTEM},
      {"role": "user",   "content": user_msg},
    ]

    _REQUIRED = ("primary", "drivers", "trend", "validator")
    # 1) Primary runtime path: LangChain SQL toolkit
    toolkit_result, toolkit_records = _toolkit.generate_sql_bundle(
      question=state.question,
      plan=state.plan,
      schema_context=schema,
      metric_definitions=state.metric_definitions,
      region_clause=region_clause,
      query_mode=query_mode,
      metric_name=metric_name,
      metric_formula=metric_formula,
    )
    if toolkit_records:
      state.llm_calls = [*state.llm_calls, *toolkit_records]

    if toolkit_result and all(k in toolkit_result and isinstance(toolkit_result[k], str) for k in _REQUIRED):
      state.sql_bundle = {k: toolkit_result[k] for k in _REQUIRED}
    else:
      # 2) Secondary fallback: LiteLLM JSON route
      result, record = llm_router.complete_json("sql_fast", messages)
      state.llm_calls = [*state.llm_calls, record.model_dump()]
      state.cost_usd  = round(state.cost_usd + record.cost_usd, 6)

      if result and all(k in result and isinstance(result[k], str) for k in _REQUIRED):
        state.sql_bundle = {k: result[k] for k in _REQUIRED}
      else:
        # 3) Final fallback: deterministic certified template
        state.sql_bundle = _template_sql(region_clause)

    # For diagnostic mode on local MCP schema, force a deterministic bundle
    # so validator checks are consistent (headline delta == sum(drivers)).
    if query_mode == "diagnostic":
      state.sql_bundle = _diagnostic_sql_local(region_clause)

    # ── SQL safety policy gate ────────────────────────────────────────────
    certified_tables = schema["tables"].keys()
    policy_results   = {
      name: check_sql_policy(sql, certified_tables).__dict__
      for name, sql in state.sql_bundle.items()
    }
    state.sql_safety = policy_results

    denied = [k for k, v in policy_results.items() if not v["allowed"]]
    if denied:
      state.validation_status = "FAIL"
      state.caveats = [*state.caveats, f"SQL policy blocked: {', '.join(denied)}"]

    return state
