from __future__ import annotations

import os
import time
from typing import Any, Dict, List

import requests


MCP_BASE_URL = os.getenv("MCP_BASE_URL", "http://localhost:9000").rstrip("/")
MCP_TIMEOUT_SECONDS = int(os.getenv("MCP_EXECUTE_TIMEOUT_SECONDS", "45"))


def execute_readonly_sql(sql: str, user_context: Dict[str, Any], query_name: str) -> Dict[str, Any]:
    """Execute SQL by calling MCP /execute so all results come from MCP local DB runtime."""
    start = time.time()
    user_id = str(user_context.get("user_id") or "anonymous")
    domain = str(user_context.get("domain") or "default")

    payload = {
        "query": sql,
        "params": {},
        "domain": domain,
        "timeout_seconds": MCP_TIMEOUT_SECONDS,
    }
    headers = {
        "Content-Type": "application/json",
        "X-User-ID": user_id,
    }

    try:
        resp = requests.post(
            f"{MCP_BASE_URL}/execute",
            json=payload,
            headers=headers,
            timeout=MCP_TIMEOUT_SECONDS,
        )
        body = resp.json()
    except Exception as exc:
        runtime_ms = int((time.time() - start) * 1000)
        return {
            "rows": [],
            "runtime_ms": runtime_ms,
            "row_count": 0,
            "applied_policies": [],
            "provenance": {
                "source": "mcp_http_error",
                "query_name": query_name,
                "mcp_base_url": MCP_BASE_URL,
                "error": str(exc),
            },
        }

    metadata = body.get("metadata", {}) if isinstance(body, dict) else {}
    rows = body.get("rows", []) if isinstance(body, dict) else []
    success = bool(body.get("success", False)) if isinstance(body, dict) else False

    runtime_ms = int(metadata.get("execution_time_ms") or (time.time() - start) * 1000)
    row_count = int(metadata.get("row_count") or len(rows))
    applied_policies = metadata.get("applied_policies", [])
    provenance = metadata.get("provenance", {})
    provenance = {**provenance, "query_name": query_name, "http_status": resp.status_code}

    if not success or resp.status_code >= 400:
        provenance = {**provenance, "error": (body or {}).get("error", f"MCP execute failed ({resp.status_code})")}
        return {
            "rows": [],
            "runtime_ms": runtime_ms,
            "row_count": 0,
            "applied_policies": applied_policies,
            "provenance": provenance,
        }

    return {
        "rows": rows,
        "runtime_ms": runtime_ms,
        "row_count": row_count,
        "applied_policies": applied_policies,
        "provenance": provenance,
    }
