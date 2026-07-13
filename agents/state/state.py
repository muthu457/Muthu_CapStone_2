from __future__ import annotations

from typing import Any, Dict, List, Literal
from pydantic import BaseModel, Field


class UserContext(BaseModel):
    user_id: str
    roles: List[str] = Field(default_factory=list)
    region_scope: List[str] = Field(default_factory=list)
    business_unit_scope: List[str] = Field(default_factory=list)
    pii_clearance: Literal["none", "masked", "full"] = "masked"
    domain: str = "sales"
    fiscal_period: str = "last_quarter"


class ValidationCheck(BaseModel):
    name: str
    status: Literal["PASS", "FAIL", "WARN"]
    expected: float | None = None
    actual: float | None = None
    tolerance: float | None = None
    detail: str = ""


class AgentState(BaseModel):
    question: str
    question_id: str
    user_context: UserContext

    plan: Dict[str, Any] = Field(default_factory=dict)
    ambiguities: List[str] = Field(default_factory=list)

    schema_context: Dict[str, Any] = Field(default_factory=dict)
    metric_definitions: Dict[str, Any] = Field(default_factory=dict)

    sql_bundle: Dict[str, str] = Field(default_factory=dict)
    sql_safety: Dict[str, Any] = Field(default_factory=dict)
    mcp_execution_meta: Dict[str, Any] = Field(default_factory=dict)

    result_sets: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)

    validation_checks: List[ValidationCheck] = Field(default_factory=list)
    validation_status: Literal["PENDING", "PASS", "FAIL", "HITL", "NEEDS_CLARIFICATION"] = "PENDING"
    retry_count: int = 0
    retry_history: List[Dict[str, Any]] = Field(default_factory=list)

    viz_metadata: Dict[str, Any] = Field(default_factory=dict)
    final_answer: Dict[str, Any] = Field(default_factory=dict)

    citations: Dict[str, Any] = Field(default_factory=dict)
    assumptions: List[str] = Field(default_factory=list)
    caveats: List[str] = Field(default_factory=list)

    trace_id: str = ""
    langsmith_run_url: str = ""
    cost_usd: float = 0.0
    latency_ms: int = 0
    llm_calls: List[Dict[str, Any]] = Field(default_factory=list)

    audit_metadata: Dict[str, Any] = Field(default_factory=dict)
