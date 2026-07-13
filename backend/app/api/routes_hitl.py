from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from backend.app.db import get_engine
from backend.app.schemas.models import HitlActionRequest, HitlEditSQLRequest
from backend.app.services.audit_service import audit_service
from backend.app.services.store import QuestionRecord, store


router = APIRouter(prefix="/v1/hitl", tags=["hitl"])


def _effective_hitl_response(payload: dict) -> str:
    final_answer = payload.get("final_answer", {}) or {}
    summary = str(final_answer.get("executive_summary", "")).strip()
    if summary:
        return summary

    audit = payload.get("audit_metadata", {}) or {}
    retry_history = payload.get("retry_history", []) or []
    caveats = payload.get("caveats", []) or []

    if retry_history:
        diagnosis = str(retry_history[-1].get("diagnosis", "")).strip()
        if diagnosis:
            return diagnosis

    return (
        str(audit.get("domain_fit_user_message", "")).strip()
        or str(audit.get("domain_fit_explanation", "")).strip()
        or (str(caveats[-1]).strip() if caveats else "")
        or "This run requires human review before a final answer can be delivered."
    )


def _is_hitl_record(record: QuestionRecord | None) -> bool:
    if not record:
        return False
    if record.status == "HITL":
        return True
    return str((record.payload or {}).get("validation_status", "")) == "HITL"


@router.get("/queue")
def get_hitl_queue() -> dict:
    pending: dict[str, dict] = {}

    with get_engine().connect() as conn:
        rows = conn.execute(text("""
            SELECT question_id, status, question, payload_json
            FROM api_questions
            ORDER BY updated_at DESC
        """)).fetchall()

    for row in rows:
        qid = row[0]
        db_status = str(row[1] or "")
        question = str(row[2] or "").strip()
        payload = {}
        try:
            payload = json.loads(row[3] or "{}")
        except Exception:
            payload = {}
        validation_status = str(payload.get("validation_status", ""))
        is_hitl = db_status == "HITL" or validation_status == "HITL"
        if not is_hitl:
            continue
        pending[qid] = {
            "question_id": qid,
            "status": "HITL",
            "validation_status": validation_status or "HITL",
            "question": question or str(payload.get("question", "")).strip(),
            "answer": _effective_hitl_response(payload),
        }

    for qid, payload in store.hitl_queue.items():
        if qid in pending:
            continue
        pending[qid] = {
            "question_id": qid,
            "status": "HITL",
            "validation_status": str(payload.get("validation_status", "HITL")) or "HITL",
            "question": str(payload.get("question", "")).strip(),
            "answer": _effective_hitl_response(payload),
        }

    return {"pending": list(pending.values())}


@router.post("/{question_id}/approve")
def approve_hitl(question_id: str, payload: HitlActionRequest) -> dict:
    record = store.get_question(question_id)
    if not record:
        raise HTTPException(status_code=404, detail="Question not found")
    if not _is_hitl_record(record):
        raise HTTPException(status_code=409, detail="Question not in HITL queue")

    record.status = "COMPLETED"
    record.current_step = "hitl_approved"
    record.payload["validation_status"] = "PASS"
    store.upsert_question(record)
    store.hitl_queue.pop(question_id, None)
    audit_service.log("hitl_approved", {"question_id": question_id, **payload.model_dump()})
    return {"ok": True, "question_id": question_id, "status": record.status}


@router.post("/{question_id}/reject")
def reject_hitl(question_id: str, payload: HitlActionRequest) -> dict:
    record = store.get_question(question_id)
    if not record:
        raise HTTPException(status_code=404, detail="Question not found")
    if not _is_hitl_record(record):
        raise HTTPException(status_code=409, detail="Question not in HITL queue")

    record.status = "FAILED"
    record.current_step = "hitl_rejected"
    record.payload["validation_status"] = "FAIL"
    store.upsert_question(record)
    store.hitl_queue.pop(question_id, None)
    audit_service.log("hitl_rejected", {"question_id": question_id, **payload.model_dump()})
    return {"ok": True, "question_id": question_id, "status": record.status}


@router.post("/{question_id}/edit-sql")
def edit_sql(question_id: str, payload: HitlEditSQLRequest) -> dict:
    record = store.get_question(question_id)
    if not record or not record.payload:
        raise HTTPException(status_code=404, detail="Question not found")
    if not _is_hitl_record(record):
        raise HTTPException(status_code=409, detail="Question not in HITL queue")

    record.payload["sql_bundle"] = payload.sql_bundle
    record.current_step = "hitl_sql_edited"
    store.upsert_question(record)
    audit_service.log("hitl_sql_edited", {"question_id": question_id, **payload.model_dump()})
    return {"ok": True, "question_id": question_id, "message": "SQL updated for reviewer flow"}
