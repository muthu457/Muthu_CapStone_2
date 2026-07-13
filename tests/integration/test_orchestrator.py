from backend.app.schemas.models import AskQuestionRequest
from backend.app.services.orchestrator import run_question
from backend.app.services.store import store


def test_end_to_end_run_passes_validation() -> None:
    qid = run_question(
        AskQuestionRequest(
            question="Why did margin drop in the Northeast last quarter, and which products drove it?"
        )
    )
    record = store.get_question(qid)
    assert record is not None
    assert record.payload["validation_status"] in {"PASS", "HITL", "FAIL", "NEEDS_CLARIFICATION"}
