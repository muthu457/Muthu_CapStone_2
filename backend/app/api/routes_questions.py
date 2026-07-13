from __future__ import annotations

import asyncio
import json
from queue import Empty

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from backend.app.schemas.models import (
    AskQuestionRequest,
    AskQuestionResponse,
    QuestionResultResponse,
    QuestionStatusResponse,
    SQLResponse,
    TraceResponse,
    ValidationCheckModel,
    ValidationResponse,
)
from backend.app.services.orchestrator import run_question_async
from backend.app.services.store import store
from backend.app.services.stream_events import event_bus, to_sse


router = APIRouter(prefix="/v1/questions", tags=["questions"])

_GENERIC_NON_ANALYTICS_SUMMARY = "Question appears non-analytics; please ask a metric- or data-focused question."


def _effective_final_answer(payload: dict) -> dict:
    final_answer = payload.get("final_answer", {}) or {}
    summary = str(final_answer.get("executive_summary", "")).strip()
    validation_status = payload.get("validation_status", "PENDING")
    audit = payload.get("audit_metadata", {}) or {}
    caveats = payload.get("caveats", []) or []
    retry_history = payload.get("retry_history", []) or []
    checks = payload.get("validation_checks", []) or []

    last_diagnosis = ""
    if retry_history:
        last_diagnosis = str(retry_history[-1].get("diagnosis", "")).strip()

    if validation_status in {"FAIL", "HITL"} and last_diagnosis:
        summary = last_diagnosis
    elif validation_status == "NEEDS_CLARIFICATION":
        llm_clarification = (
            str(audit.get("domain_fit_user_message", "")).strip()
            or str(audit.get("domain_fit_explanation", "")).strip()
        )
        if llm_clarification and (not summary or summary == _GENERIC_NON_ANALYTICS_SUMMARY):
            summary = llm_clarification
    elif not summary:
        if validation_status == "NEEDS_CLARIFICATION":
            summary = (
                str(audit.get("domain_fit_user_message", "")).strip()
                or str(audit.get("domain_fit_explanation", "")).strip()
                or (str(caveats[-1]).strip() if caveats else "")
                or "The question needs clarification before a governed analytics answer can be generated."
            )
        elif validation_status in {"FAIL", "HITL"}:
            if last_diagnosis:
                summary = last_diagnosis
            else:
                failed = [c for c in checks if c.get("status") == "FAIL"]
                if failed:
                    names = ", ".join(str(c.get("name", "unknown_check")) for c in failed)
                    summary = f"Validation failed for: {names}. Please review SQL and retry."
                else:
                    summary = "The run did not pass validation, so a final narrated answer is not yet available."
        else:
            summary = "Summary is temporarily unavailable for this run."

    return {
        **final_answer,
        "executive_summary": summary,
        "validation_status": validation_status,
        "assumptions": payload.get("assumptions", []),
        "caveats": payload.get("caveats", []),
        "sql_used": payload.get("sql_bundle", {}),
    }


@router.get("/history")
def question_history(limit: int = 100) -> dict:
    """Return recent asked questions persisted in the local SQLite DB."""
    safe_limit = max(1, min(limit, 500))
    try:
        from backend.app.db import get_engine
        from sqlalchemy import text

        with get_engine().connect() as conn:
            rows = conn.execute(text("""
                SELECT
                    question_id,
                    status,
                    current_step,
                    question,
                    user_id,
                    domain,
                    fiscal_period,
                    created_at,
                    updated_at,
                    payload_json
                FROM api_questions
                ORDER BY updated_at DESC
                LIMIT :lim
            """), {"lim": safe_limit}).fetchall()

        items = []
        for r in rows:
            payload = {}
            try:
                payload = json.loads(r[9] or "{}")
            except Exception:
                payload = {}
            final_answer = _effective_final_answer(payload)
            items.append({
                "question_id": r[0],
                "status": r[1],
                "current_step": r[2],
                "question": r[3],
                "user_id": r[4],
                "domain": r[5],
                "fiscal_period": r[6],
                "created_at": r[7],
                "updated_at": r[8],
                "validation_status": payload.get("validation_status", "PENDING"),
                "answer": final_answer.get("executive_summary", ""),
            })
        return {"items": items, "count": len(items)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read history: {exc}")


@router.post("/ask", response_model=AskQuestionResponse)
def ask_question(payload: AskQuestionRequest) -> AskQuestionResponse:
    question_id = run_question_async(payload)
    record = store.get_question(question_id)
    if not record:
        raise HTTPException(status_code=500, detail="Question record not found")
    trace_id = record.payload.get("trace_id", "")
    return AskQuestionResponse(question_id=question_id, status="RUNNING", trace_id=trace_id)


@router.get("/{question_id}/status", response_model=QuestionStatusResponse)
def question_status(question_id: str) -> QuestionStatusResponse:
    record = store.get_question(question_id)
    if not record:
        raise HTTPException(status_code=404, detail="Question not found")
    retry_count = record.payload.get("retry_count", 0) if record.payload else 0
    return QuestionStatusResponse(
        question_id=question_id,
        status=record.status,
        current_step=record.current_step,
        retry_count=retry_count,
    )


@router.get("/{question_id}/result", response_model=QuestionResultResponse)
def question_result(question_id: str) -> QuestionResultResponse:
    record = store.get_question(question_id)
    if not record:
        raise HTTPException(status_code=404, detail="Question not found")
    if not record.payload:
        raise HTTPException(status_code=409, detail="Result not ready")

    payload = record.payload

    final_answer = _effective_final_answer(payload)
    validation_status = payload.get("validation_status", "PENDING")

    return QuestionResultResponse(
        question_id=question_id,
        validation_status=validation_status,
        final_answer=final_answer,
        result_sets=payload.get("result_sets", {}),
        viz_metadata=payload.get("viz_metadata", {}),
        citations=payload.get("citations", {}),
        validation_checks=[ValidationCheckModel(**c) for c in payload.get("validation_checks", [])],
        mcp_execution_meta=payload.get("mcp_execution_meta", {}),
        cost_usd=payload.get("cost_usd", 0.0),
        latency_ms=payload.get("latency_ms", 0),
    )


@router.get("/{question_id}/sql", response_model=SQLResponse)
def question_sql(question_id: str) -> SQLResponse:
    record = store.get_question(question_id)
    if not record or not record.payload:
        raise HTTPException(status_code=404, detail="Question not found")
    payload = record.payload
    meta = payload.get("mcp_execution_meta", {})
    return SQLResponse(
        question_id=question_id,
        sql_bundle=payload.get("sql_bundle", {}),
        sql_safety=payload.get("sql_safety", {}),
        runtime_ms=meta.get("runtime_ms", 0),
        row_count=meta.get("row_count", 0),
    )


@router.get("/{question_id}/validation", response_model=ValidationResponse)
def question_validation(question_id: str) -> ValidationResponse:
    record = store.get_question(question_id)
    if not record or not record.payload:
        raise HTTPException(status_code=404, detail="Question not found")
    payload = record.payload
    checks = [ValidationCheckModel(**c) for c in payload.get("validation_checks", [])]
    return ValidationResponse(
        question_id=question_id,
        validation_status=payload.get("validation_status", "PENDING"),
        checks=checks,
        retry_count=payload.get("retry_count", 0),
    )


@router.get("/{question_id}/trace", response_model=TraceResponse)
def question_trace(question_id: str) -> TraceResponse:
    record = store.get_question(question_id)
    if not record or not record.payload:
        raise HTTPException(status_code=404, detail="Question not found")
    payload = record.payload

    timeline = event_bus.history_for(question_id)
    timeline_sorted = sorted(timeline, key=lambda e: int(e.get("event_ts_ms", 0) or 0))
    ordered_steps: list[str] = []
    seen = set()
    for evt in timeline_sorted:
        step = str(evt.get("step", "")).strip()
        if not step or step in {"queued", "started", "completed", "error"}:
            continue
        if step not in seen:
            ordered_steps.append(step)
            seen.add(step)

    step_events = [
        e for e in timeline_sorted
        if str(e.get("step", "")).strip() not in {"", "queued", "started", "completed", "error"}
    ]
    completed_ts = 0
    for e in timeline_sorted:
        if e.get("step") == "completed":
            completed_ts = int(e.get("event_ts_ms", 0) or 0)
            break

    agent_durations: list[dict] = []
    for idx, e in enumerate(step_events):
        step = str(e.get("step", "")).strip()
        start_ts = int(e.get("event_ts_ms", 0) or 0)
        if start_ts <= 0:
            continue
        if idx + 1 < len(step_events):
            end_ts = int(step_events[idx + 1].get("event_ts_ms", start_ts) or start_ts)
        else:
            end_ts = completed_ts if completed_ts > 0 else start_ts + 100
        if end_ts < start_ts:
            end_ts = start_ts

        agent_durations.append({
            "agent": step,
            "start_ts_ms": start_ts,
            "end_ts_ms": end_ts,
            "duration_ms": max(0, end_ts - start_ts),
        })

    return TraceResponse(
        question_id=question_id,
        trace_id=payload.get("trace_id", ""),
        langsmith_run_url=payload.get("langsmith_run_url", ""),
        cost_usd=payload.get("cost_usd", 0.0),
        latency_ms=payload.get("latency_ms", 0),
        model_routing={
            "planner": "strong",
            "sql": "cheap-fast",
            "validator": "strong",
            "narrator": "cheap-fast",
        },
        agents_executed=ordered_steps,
        llm_calls=payload.get("llm_calls", []),
        sql_bundle=payload.get("sql_bundle", {}),
        sql_safety=payload.get("sql_safety", {}),
        mcp_execution_meta=payload.get("mcp_execution_meta", {}),
        audit_metadata=payload.get("audit_metadata", {}),
        retry_history=payload.get("retry_history", []),
        timeline_events=timeline_sorted,
        agent_durations=agent_durations,
    )


@router.get("/{question_id}/events")
def question_events(question_id: str) -> StreamingResponse:
    q = event_bus.queue_for(question_id)

    async def event_generator():
        try:
            while True:
                try:
                    # Pull from thread-safe queue without blocking event loop.
                    event = await asyncio.to_thread(q.get, True, 1.0)
                except Empty:
                    # Keep connection alive while awaiting next LangGraph node update.
                    yield "event: heartbeat\ndata: {}\n\n"
                    continue

                yield to_sse(event)
                if event.get("step") in {"completed", "error"}:
                    break
        finally:
            event_bus.unsubscribe(question_id, q)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
