from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import text


@dataclass
class QuestionRecord:
    question_id: str
    status: str = "RUNNING"
    current_step: str = "queued"
    payload: Dict[str, Any] = field(default_factory=dict)


class SQLiteStore:
    """Persists question state to the shared local SQLite database."""

    def __init__(self) -> None:
        # hitl_queue is small and ephemeral – keep in memory.
        self.hitl_queue: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _engine():
        from backend.app.db import get_engine
        return get_engine()

    def upsert_question(self, record: QuestionRecord) -> None:
        payload = record.payload or {}
        payload_json = json.dumps(payload)
        uctx = payload.get("user_context") or {}
        if isinstance(uctx, dict):
            user_id       = uctx.get("user_id", "")
            domain        = uctx.get("domain", "")
            fiscal_period = uctx.get("fiscal_period", "")
        else:
            user_id = domain = fiscal_period = ""
        question_text = payload.get("question", "")
        now = datetime.now(timezone.utc).isoformat()
        with self._engine().begin() as conn:
            conn.execute(text("""
                INSERT INTO api_questions
                    (question_id, status, current_step, question, user_id, domain,
                     fiscal_period, payload_json, created_at, updated_at)
                VALUES
                    (:qid, :status, :step, :question, :user_id, :domain,
                     :fp, :payload, :now, :now)
                ON CONFLICT(question_id) DO UPDATE SET
                    status        = excluded.status,
                    current_step  = excluded.current_step,
                    question      = CASE WHEN excluded.question != ''
                                    THEN excluded.question ELSE api_questions.question END,
                    user_id       = CASE WHEN excluded.user_id != ''
                                    THEN excluded.user_id ELSE api_questions.user_id END,
                    domain        = CASE WHEN excluded.domain != ''
                                    THEN excluded.domain ELSE api_questions.domain END,
                    fiscal_period = CASE WHEN excluded.fiscal_period != ''
                                    THEN excluded.fiscal_period ELSE api_questions.fiscal_period END,
                    payload_json  = excluded.payload_json,
                    updated_at    = excluded.updated_at
            """), {
                "qid":      record.question_id,
                "status":   record.status,
                "step":     record.current_step,
                "question": question_text,
                "user_id":  user_id,
                "domain":   domain,
                "fp":       fiscal_period,
                "payload":  payload_json,
                "now":      now,
            })

    def get_question(self, question_id: str) -> Optional[QuestionRecord]:
        with self._engine().connect() as conn:
            row = conn.execute(
                text("SELECT question_id, status, current_step, payload_json "
                     "FROM api_questions WHERE question_id = :qid"),
                {"qid": question_id},
            ).fetchone()
        if row is None:
            return None
        try:
            payload = json.loads(row[3] or "{}")
        except Exception:
            payload = {}
        return QuestionRecord(
            question_id=row[0],
            status=row[1],
            current_step=row[2],
            payload=payload,
        )


store = SQLiteStore()
