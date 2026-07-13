from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class AskQuestionRequest(BaseModel):
    question: str


class AskQuestionResponse(BaseModel):
    question_id: str
    status: Literal["RUNNING", "COMPLETED", "FAILED", "HITL", "NEEDS_CLARIFICATION"]
    trace_id: str


class QuestionStatusResponse(BaseModel):
    question_id: str
    status: Literal["RUNNING", "COMPLETED", "FAILED", "HITL", "NEEDS_CLARIFICATION"]
    current_step: str
    retry_count: int


class ValidationCheckModel(BaseModel):
    name: str
    status: str
    expected: Optional[float] = None
    actual: Optional[float] = None
    tolerance: Optional[float] = None
    detail: str = ""


class QuestionResultResponse(BaseModel):
    question_id: str
    validation_status: str
    final_answer: Dict[str, Any]
    result_sets: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)
    viz_metadata: Dict[str, Any] = Field(default_factory=dict)
    citations: Dict[str, Any] = Field(default_factory=dict)
    validation_checks: List[ValidationCheckModel] = Field(default_factory=list)
    mcp_execution_meta: Dict[str, Any] = Field(default_factory=dict)
    cost_usd: float = 0.0
    latency_ms: int = 0


class SQLResponse(BaseModel):
    question_id: str
    sql_bundle: Dict[str, str]
    sql_safety: Dict[str, Any]
    runtime_ms: int = 0
    row_count: int = 0


class ValidationResponse(BaseModel):
    question_id: str
    validation_status: str
    checks: List[ValidationCheckModel]
    retry_count: int


class TraceResponse(BaseModel):
    question_id: str
    trace_id: str
    langsmith_run_url: str
    cost_usd: float
    latency_ms: int
    model_routing: Dict[str, Any]
    agents_executed: List[str] = Field(default_factory=list)
    llm_calls: List[Dict[str, Any]] = Field(default_factory=list)
    sql_bundle: Dict[str, str] = Field(default_factory=dict)
    sql_safety: Dict[str, Any] = Field(default_factory=dict)
    mcp_execution_meta: Dict[str, Any] = Field(default_factory=dict)
    audit_metadata: Dict[str, Any] = Field(default_factory=dict)
    retry_history: List[Dict[str, Any]] = Field(default_factory=list)
    timeline_events: List[Dict[str, Any]] = Field(default_factory=list)
    agent_durations: List[Dict[str, Any]] = Field(default_factory=list)


class HitlActionRequest(BaseModel):
    reviewer: str
    comment: str = ""


class HitlEditSQLRequest(BaseModel):
    reviewer: str
    comment: str
    sql_bundle: Dict[str, str]
