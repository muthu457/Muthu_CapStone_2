from __future__ import annotations

import json
from pathlib import Path

from backend.app.schemas.models import AskQuestionRequest
from backend.app.services.orchestrator import run_question
from backend.app.services.store import store


def run() -> None:
    data = Path("evaluation/offline/dataset.jsonl").read_text(encoding="utf-8").splitlines()
    total = len(data)
    passed = 0

    for line in data:
        row = json.loads(line)
        question = row["question"]
        expected = row["expected"]

        qid = run_question(AskQuestionRequest(question=question))
        record = store.get_question(qid)
        if not record:
            continue
        status = record.payload.get("validation_status")
        if status == expected.get("validation_status"):
            passed += 1

    print({"total": total, "passed": passed, "accuracy": passed / total if total else 0})


if __name__ == "__main__":
    run()
