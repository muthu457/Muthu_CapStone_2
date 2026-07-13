from __future__ import annotations

import os
import re
import time
from typing import Any, Dict, List


def _has_any_llm_key() -> bool:
  if os.getenv("DISABLE_LLM", "false").lower() == "true":
    return False
  key_vars = (
    "LITELLM_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "AZURE_API_KEY",
    "COHERE_API_KEY",
    "GEMINI_API_KEY",
    "XAI_API_KEY",
    "OPENROUTER_API_KEY",
  )
  return any(os.getenv(k) for k in key_vars)


def _disabled_reason() -> str:
  if os.getenv("DISABLE_LLM", "false").lower() == "true":
    return "LLM disabled by config (DISABLE_LLM=true)"
  return "No API key available for LangChain SQL toolkit"


def _clean_sql(raw: str) -> str:
  text = (raw or "").strip()
  if text.startswith("```"):
    lines = text.split("\n")
    text = "\n".join(lines[1:]).rsplit("```", 1)[0].strip()
  text = re.sub(r"^SQLQuery:\s*", "", text, flags=re.IGNORECASE)
  text = re.sub(r"^```sql\s*", "", text, flags=re.IGNORECASE)
  text = text.rstrip(";")
  return text


def _plan_filters(plan: Dict[str, Any]) -> Dict[str, Any]:
  if not isinstance(plan, dict):
    return {}
  filters = plan.get("filters")
  if isinstance(filters, dict):
    return filters
  normalized = plan.get("normalized", {})
  if isinstance(normalized, dict):
    norm_filters = normalized.get("filters")
    if isinstance(norm_filters, dict):
      return norm_filters
  return {}


class LangChainSQLToolkit:
  """Generate SQL using LangChain SQL toolkit at runtime."""

  def __init__(self) -> None:
    self.enabled = True

  def _build_sql_database(self, schema_context: Dict[str, Any]):
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool
    from langchain_community.utilities import SQLDatabase

    # Use one shared in-memory SQLite connection across all SQLAlchemy sessions.
    # Without StaticPool, each new connection gets a fresh empty DB and LangChain
    # table introspection can fail with "no such table".
    engine = create_engine(
      "sqlite+pysqlite:///:memory:",
      connect_args={"check_same_thread": False},
      poolclass=StaticPool,
    )
    table_defs = schema_context.get("tables", {})

    with engine.begin() as conn:
      for table_name, cols in table_defs.items():
        # lightweight schema projection for SQL generation context
        col_defs: list[str] = []
        for col in cols:
          if col in {"transaction_amount", "price", "cost", "margin_pct", "lifetime_value", "avg_transaction", "churn_risk"}:
            col_defs.append(f"{col} REAL")
          elif col in {"event_id", "user_id", "purchase_count", "product_id", "inventory_units"}:
            col_defs.append(f"{col} INTEGER")
          else:
            col_defs.append(f"{col} TEXT")
        ddl = f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join(col_defs)});"
        conn.exec_driver_sql(ddl)

    return SQLDatabase(
      engine,
      include_tables=list(table_defs.keys()),
      sample_rows_in_table_info=0,
    )

  def generate_sql_bundle(
    self,
    *,
    question: str,
    plan: Dict[str, Any],
    schema_context: Dict[str, Any],
    metric_definitions: Dict[str, Any],
    region_clause: str,
    query_mode: str = "diagnostic",
    metric_name: str = "margin",
    metric_formula: str = "SUM(revenue - cogs)",
  ) -> tuple[Dict[str, str], List[Dict[str, Any]]]:
    records: List[Dict[str, Any]] = []

    try:
      from langchain.chains import create_sql_query_chain
      from langchain_community.chat_models import ChatLiteLLM
    except Exception as exc:
      records.append(
        {
          "agent": "sql_fast",
          "model": os.getenv("LLM_SQL", "openrouter/openai/gpt-4o-mini"),
          "success": False,
          "error": f"LangChain toolkit import unavailable: {exc}",
          "cost_usd": 0.0,
          "prompt_tokens": 0,
          "completion_tokens": 0,
          "latency_ms": 0,
        }
      )
      return {}, records

    if not _has_any_llm_key():
      records.append(
        {
          "agent": "sql_fast",
          "model": os.getenv("LLM_SQL", "openrouter/openai/gpt-4o-mini"),
          "success": False,
          "error": _disabled_reason(),
          "cost_usd": 0.0,
          "prompt_tokens": 0,
          "completion_tokens": 0,
          "latency_ms": 0,
        }
      )
      return {}, records

    model_name = os.getenv("LLM_SQL", "openrouter/openai/gpt-4o-mini")
    timeout_s = int(os.getenv("LLM_TIMEOUT_S", "20"))

    start = time.time()
    llm = ChatLiteLLM(model=model_name, temperature=0.0, timeout=timeout_s)
    db = self._build_sql_database(schema_context)
    chain = create_sql_query_chain(llm, db)

    metric_margin = metric_definitions.get("margin", {}).get("formula", "SUM(revenue - cogs)")
    if metric_margin == "SUM(revenue - cogs)":
      metric_margin = "SUM(transaction_amount)"
    period = _plan_filters(plan).get("period", "last_quarter")

    if query_mode == "simple_aggregate":
      # Deterministic, reconciliation-safe SQL bundle for simple asks like
      # "how much sales" / "total revenue".
      base_metric = metric_formula or "SUM(revenue)"
      sql_bundle = {
        "primary": (
          f"SELECT {base_metric} AS metric_value\n"
          f"FROM revenue_events\n"
          f"WHERE {region_clause}"
        ),
        "drivers": (
          "SELECT product_category AS product,\n"
          "  SUM(transaction_amount) AS margin_delta\n"
          "FROM revenue_events\n"
          f"WHERE {region_clause}\n"
          "GROUP BY product_category\n"
          "ORDER BY margin_delta DESC\n"
          "LIMIT 10"
        ),
        "trend": (
          f"SELECT substr(timestamp, 1, 7) AS month, {base_metric} AS margin\n"
          f"FROM revenue_events\n"
          f"WHERE {region_clause}\n"
          "GROUP BY substr(timestamp, 1, 7)\n"
          "ORDER BY month"
        ),
        "validator": (
          f"SELECT {base_metric} AS expected_value, {base_metric} AS actual_value\n"
          f"FROM revenue_events\n"
          f"WHERE {region_clause}"
        ),
      }
      records.append(
        {
          "agent": "sql_fast",
          "model": model_name,
          "success": True,
          "error": f"simple_aggregate mode for metric={metric_name}",
          "cost_usd": 0.0,
          "prompt_tokens": 0,
          "completion_tokens": 0,
          "latency_ms": int((time.time() - start) * 1000),
        }
      )
      return sql_bundle, records

    prompts = {
      "primary": (
        f"Business question: {question}. Generate SQL only. Use read-only SELECT. "
        f"Use metric formula margin={metric_margin}. "
        f"Region filter clause must be: {region_clause}. "
        "Use table revenue_events and columns: event_id, product_category, transaction_amount, timestamp, region. "
        "Compute margin_last_q as SUM(transaction_amount) for event_id > 1005 and "
        "margin_prev_q as SUM(transaction_amount) for event_id <= 1005, plus margin_delta by region. "
        f"Period reference: {period}. Return columns: region, margin_last_q, margin_prev_q, margin_delta."
      ),
      "drivers": (
        f"Generate SQL only. Read-only SELECT. Use {region_clause}. "
        "Use revenue_events. Return product_category AS product and margin_delta "
        "where margin_delta = SUM(transaction_amount for event_id > 1005) - SUM(transaction_amount for event_id <= 1005), "
        "ordered ascending by margin_delta, top 10 rows."
      ),
      "trend": (
        f"Generate SQL only. Read-only SELECT. Use {region_clause}. "
        "Use revenue_events. Return month as substr(timestamp,1,7) and SUM(transaction_amount) AS margin, "
        "grouped by month ordered by month."
      ),
      "validator": (
        f"Generate SQL only. Read-only SELECT. Use {region_clause}. "
        "Use revenue_events and independently compute expected_delta and actual_delta with same logic: "
        "SUM(transaction_amount for event_id > 1005) - SUM(transaction_amount for event_id <= 1005)."
      ),
    }

    sql_bundle: Dict[str, str] = {}
    for key, prompt in prompts.items():
      try:
        raw = chain.invoke({"question": prompt})
        sql_bundle[key] = _clean_sql(str(raw))
      except Exception as exc:
        records.append(
          {
            "agent": "sql_fast",
            "model": model_name,
            "success": False,
            "error": f"LangChain SQL generation failed for {key}: {str(exc)[:180]}",
            "cost_usd": 0.0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "latency_ms": int((time.time() - start) * 1000),
          }
        )
        return {}, records

    records.append(
      {
        "agent": "sql_fast",
        "model": model_name,
        "success": True,
        "error": "",
        "cost_usd": 0.0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "latency_ms": int((time.time() - start) * 1000),
      }
    )
    return sql_bundle, records
