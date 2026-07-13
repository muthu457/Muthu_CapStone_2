from __future__ import annotations

import threading
from uuid import uuid4

from agents.state.state import AgentState, UserContext
from agents.supervisor.graph import SupervisorGraph
from backend.app.schemas.models import AskQuestionRequest
from backend.app.services.audit_service import audit_service
from backend.app.services.store import QuestionRecord, store
from backend.app.services.stream_events import event_bus


graph = SupervisorGraph(max_retries=2)


def _execute_question(question_id: str, payload: AskQuestionRequest) -> None:
    record = store.get_question(question_id)
    if not record:
        return

    record.current_step = "started"
    store.upsert_question(record)
    event_bus.publish(question_id, {"step": "started", "data": {"question_id": question_id}})

    user_ctx = UserContext(
        user_id=question_id,
        roles=["business_user"],
        region_scope=["Northeast", "Midwest"],
        business_unit_scope=["Consumer"],
        pii_clearance="masked",
    )

    state = AgentState(question=payload.question, question_id=question_id, user_context=user_ctx)

    def event_callback(event: dict) -> None:
        record.current_step = event.get("step", "running")
        store.upsert_question(record)
        event_bus.publish(question_id, event)

    audit_service.log("question_received", payload.model_dump())
    final_state = graph.run(state, event_cb=event_callback)

    status = "COMPLETED" if final_state.validation_status == "PASS" else (
        "HITL" if final_state.validation_status == "HITL" else (
            "NEEDS_CLARIFICATION" if final_state.validation_status == "NEEDS_CLARIFICATION" else "FAILED"
        )
    )
    record.status = status
    record.current_step = "done"
    record.payload = final_state.model_dump()
    store.upsert_question(record)

    if status == "HITL":
        store.hitl_queue[question_id] = record.payload

    # ── Persist LLM calls + agent run timeline to DB ─────────────────────────
    try:
        from backend.app.db import get_engine
        from sqlalchemy import text
        timeline = event_bus.history_for(question_id)
        step_events = sorted(
            [e for e in timeline
             if str(e.get("step", "")) not in {"", "queued", "started", "completed", "error", "heartbeat"}],
            key=lambda e: int(e.get("event_ts_ms", 0) or 0),
        )
        completed_ts = next(
            (int(e.get("event_ts_ms", 0) or 0) for e in timeline if e.get("step") == "completed"), 0
        )
        with get_engine().begin() as conn:
            for idx, e in enumerate(step_events):
                agent_name = str(e.get("step", ""))
                start_ts = int(e.get("event_ts_ms", 0) or 0)
                end_ts = (
                    int(step_events[idx + 1].get("event_ts_ms", start_ts) or start_ts)
                    if idx + 1 < len(step_events)
                    else (completed_ts if completed_ts > 0 else start_ts + 100)
                )
                conn.execute(text("""
                    INSERT INTO api_agent_runs
                        (question_id, agent, start_ts_ms, end_ts_ms, duration_ms, status)
                    VALUES (:qid, :agent, :start, :end, :dur, :status)
                """), {
                    "qid":    question_id,
                    "agent":  agent_name,
                    "start":  start_ts,
                    "end":    max(start_ts, end_ts),
                    "dur":    max(0, end_ts - start_ts),
                    "status": status,
                })
            for call in (final_state.llm_calls or []):
                conn.execute(text("""
                    INSERT INTO api_llm_calls
                        (question_id, agent, model, prompt_tokens, completion_tokens,
                         cost_usd, latency_ms, success, error)
                    VALUES (:qid, :agent, :model, :pt, :ct, :cost, :lat, :ok, :err)
                """), {
                    "qid":   question_id,
                    "agent": call.get("agent", ""),
                    "model": call.get("model", ""),
                    "pt":    call.get("prompt_tokens", 0),
                    "ct":    call.get("completion_tokens", 0),
                    "cost":  call.get("cost_usd", 0.0),
                    "lat":   call.get("latency_ms", 0),
                    "ok":    1 if call.get("success", True) else 0,
                    "err":   call.get("error", ""),
                })
    except Exception:
        pass  # Never fail the orchestrator on a DB error

    audit_service.log(
        "question_completed",
        {
            "question_id": question_id,
            "status": status,
            "trace_id": final_state.trace_id,
            "retry_count": final_state.retry_count,
            "validation_status": final_state.validation_status,
        },
    )


def run_question(payload: AskQuestionRequest) -> str:
    """Synchronous execution (kept for tests/evaluation scripts)."""
    question_id = f"q_{uuid4().hex[:10]}"
    record = QuestionRecord(question_id=question_id, status="RUNNING", current_step="created", payload={})
    store.upsert_question(record)
    _execute_question(question_id, payload)
    return question_id


def run_question_async(payload: AskQuestionRequest) -> str:
    """Asynchronous execution for API: returns immediately and streams events while running."""
    question_id = f"q_{uuid4().hex[:10]}"
    record = QuestionRecord(question_id=question_id, status="RUNNING", current_step="queued", payload={})
    store.upsert_question(record)

    # Emit initial queue event so SSE consumers can attach immediately.
    event_bus.publish(question_id, {"step": "queued", "data": {"question_id": question_id}})

    worker = threading.Thread(
        target=_execute_question,
        args=(question_id, payload),
        daemon=True,
        name=f"question-worker-{question_id}",
    )
    worker.start()

    return question_id
