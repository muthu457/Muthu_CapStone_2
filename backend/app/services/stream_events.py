from __future__ import annotations

import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from queue import Queue
from threading import Lock
from typing import Dict, List

from pydantic import BaseModel
from sqlalchemy import text


class EventBus:
    def __init__(self) -> None:
        self._lock = Lock()
        self._subscribers: Dict[str, List[Queue]] = defaultdict(list)
        self._history: Dict[str, List[dict]] = defaultdict(list)

    def publish(self, question_id: str, event: dict) -> None:
        event_copy = dict(event)
        ts_ms = int(time.time() * 1000)
        if "event_ts_ms" not in event_copy:
            event_copy["event_ts_ms"] = ts_ms
        if "event_ts_iso" not in event_copy:
            event_copy["event_ts_iso"] = datetime.now(timezone.utc).isoformat()

        with self._lock:
            self._history[question_id].append(event_copy)
            # Fan-out to all active subscribers.
            for q in list(self._subscribers.get(question_id, [])):
                q.put(event_copy)

        # Persist to DB (best-effort – never break SSE on DB error).
        step = str(event_copy.get("step", ""))
        if step and step != "heartbeat":
            try:
                from backend.app.db import get_engine
                with get_engine().begin() as conn:
                    conn.execute(text("""
                        INSERT INTO api_stream_events
                            (question_id, step, event_json, event_ts_ms, event_ts_iso)
                        VALUES (:qid, :step, :event_json, :ts_ms, :ts_iso)
                    """), {
                        "qid":        question_id,
                        "step":       step,
                        "event_json": json.dumps(event_copy, default=_json_default),
                        "ts_ms":      event_copy.get("event_ts_ms", 0),
                        "ts_iso":     event_copy.get("event_ts_iso", ""),
                    })
            except Exception:
                pass

    def queue_for(self, question_id: str) -> Queue:
        q: Queue = Queue()
        with self._lock:
            # Replay past events for late subscribers.
            for event in self._history.get(question_id, []):
                q.put(event)
            self._subscribers[question_id].append(q)
        return q

    def unsubscribe(self, question_id: str, q: Queue) -> None:
        with self._lock:
            if question_id in self._subscribers:
                self._subscribers[question_id] = [x for x in self._subscribers[question_id] if x is not q]

    def history_for(self, question_id: str) -> List[dict]:
        with self._lock:
            in_mem = list(self._history.get(question_id, []))
        if in_mem:
            return in_mem
        # Not in memory (e.g. after backend restart) – fall back to DB.
        try:
            from backend.app.db import get_engine
            with get_engine().connect() as conn:
                rows = conn.execute(
                    text("SELECT event_json FROM api_stream_events "
                         "WHERE question_id = :qid ORDER BY id ASC"),
                    {"qid": question_id},
                ).fetchall()
            events = []
            for row in rows:
                try:
                    events.append(json.loads(row[0]))
                except Exception:
                    pass
            with self._lock:
                if question_id not in self._history:
                    self._history[question_id] = list(events)
            return events
        except Exception:
            return []


event_bus = EventBus()


def _json_default(value):
    if isinstance(value, BaseModel):
        return value.model_dump()
    if hasattr(value, "__dict__"):
        return value.__dict__
    return str(value)


def to_sse(event: dict) -> str:
    return f"data: {json.dumps(event, default=_json_default)}\\n\\n"
