from __future__ import annotations

from pathlib import Path
import json


def aggregate_metrics(audit_file: str = "audit_logs/events.jsonl") -> dict:
    path = Path(audit_file)
    if not path.exists():
        return {"events": 0}

    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    completed = [e for e in events if e.get("event_type") == "question_completed"]
    guardrail_triggers = [e for e in events if e.get("event_type") == "guardrail_trigger"]

    return {
        "events": len(events),
        "completed": len(completed),
        "guardrail_trigger_rate": (len(guardrail_triggers) / len(completed)) if completed else 0,
    }


if __name__ == "__main__":
    print(aggregate_metrics())
