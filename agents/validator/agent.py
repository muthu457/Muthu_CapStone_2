from __future__ import annotations

import json

from agents.llm_router import llm_router
from agents.state.state import AgentState, ValidationCheck


def _plan_filters(plan: dict) -> dict:
    if not isinstance(plan, dict):
        return {}
    filters = plan.get("filters")
    if isinstance(filters, dict):
        return filters
    normalized = plan.get("normalized", {})
    if isinstance(normalized, dict):
        norm_filters = normalized.get("filters")
        if isinstance(norm_filters, dict):
            return norm_filters
    return {}


def _first_numeric(row: dict, *keys) -> float:
    """Return the first numeric value found in row by trying keys in order.
    Falls back to the first numeric value in the row if no key matches."""
    for k in keys:
        v = row.get(k)
        if v is not None:
            try:
                return float(v)
            except Exception:
                continue
    for v in row.values():
        try:
            return float(v)
        except Exception:
            continue
    return 0.0


def _sum_primary_metric(rows: list[dict]) -> float:
    """Aggregate the comparable primary metric across all primary rows.

    Prefers explicit metric-like columns, then falls back to first numeric per row.
    """
    total = 0.0
    for row in rows or []:
        total += _first_numeric(
            row,
            "metric_value",
            "margin_delta",
            "delta",
            "value",
            "total",
            "amount",
        )
    return total


class ValidatorAgent:
    """
    Deterministic reconciliation gate.
    All checks use pure arithmetic — no LLM involvement in pass/fail decisions.
    LLM is used to generate a concise human-readable validation explanation
    for traceability on every run (PASS/FAIL) and targeted guidance on FAIL.
    """

    def run(self, state: AgentState) -> AgentState:
        query_mode = state.audit_metadata.get("query_mode", "diagnostic")
        primary   = state.result_sets.get("primary",   [])
        drivers   = state.result_sets.get("drivers",   [])
        validator = state.result_sets.get("validator", [])

        checks: list[ValidationCheck] = []

        # ── 1. Result presence ────────────────────────────────────────────────
        required_missing = (not primary) or (not validator)
        has_drivers = bool(drivers)

        if required_missing:
            checks.append(ValidationCheck(
                name="result_presence", status="FAIL",
                detail="One or more required result sets are missing.",
            ))
            state.validation_checks = checks
            state.validation_status = "FAIL"
            explanation = self._explain_validation(state, checks)
            if explanation:
                state.caveats = [*state.caveats, f"Validator note: {explanation}"]
            state.final_answer = {
                "executive_summary": explanation or "Validation failed because required result sets were missing.",
                "validation_status": "FAIL",
                "assumptions": state.assumptions,
                "caveats": state.caveats,
                "sql_used": state.sql_bundle,
            }
            state.retry_history = [
                *state.retry_history,
                {"retry": state.retry_count, "reason": "missing_result_sets", "diagnosis": explanation},
            ]
            return state

        # ── 2. Aggregate reconciliation ───────────────────────────────────────
        # Generic column resolution — works regardless of SQL column naming
        primary_value  = _sum_primary_metric(primary)
        expected_value = _first_numeric(validator[0], "expected_value", "expected_delta")
        actual_value   = _first_numeric(validator[0], "actual_value",   "actual_delta")

        # If validator row has no expected/actual keys, compare directly to primary
        if expected_value == 0.0 and actual_value == 0.0:
            expected_value = primary_value
            actual_value   = _first_numeric(validator[0])

        checks.append(ValidationCheck(
            name="aggregate_reconciliation",
            status="PASS" if abs(expected_value - actual_value) <= 1 else "FAIL",
            expected=expected_value, actual=actual_value, tolerance=1,
            detail="Primary metric reconciles with independent validator SQL",
        ))

        checks.append(ValidationCheck(
            name="primary_vs_validator_consistency",
            status="PASS" if abs(primary_value - actual_value) <= 1 else "FAIL",
            expected=primary_value, actual=actual_value, tolerance=1,
            detail="Primary aggregate matches validator aggregate",
        ))

        # ── 3. Driver rollup (only if drivers result set exists) ──────────────
        if query_mode != "simple_aggregate" and has_drivers:
            drivers_sum = sum(_first_numeric(d) for d in drivers)
            checks.append(ValidationCheck(
                name="driver_rollup_reconciliation",
                status="PASS" if abs(primary_value - drivers_sum) <= 1 else "FAIL",
                expected=primary_value, actual=drivers_sum, tolerance=1,
                detail="Sum of driver rows equals primary aggregate",
            ))

        state.validation_checks = checks
        failed = [c for c in checks if c.status == "FAIL"]
        state.validation_status = "PASS" if not failed else "FAIL"

        # ── 4. LLM explanation on every run for traceability ─────────────────
        explanation = self._explain_validation(state, checks)
        if explanation:
            state.caveats = [*state.caveats, f"Validator note: {explanation}"]

        if failed:
            state.final_answer = {
                "executive_summary": explanation or "Validation failed for this run.",
                "validation_status": "FAIL",
                "assumptions": state.assumptions,
                "caveats": state.caveats,
                "sql_used": state.sql_bundle,
            }

        # ── 5. Retry diagnosis payload on failure (does NOT affect pass/fail) ─
        if failed:
            state.retry_history = [
                *state.retry_history,
                {
                    "retry":     state.retry_count,
                    "reason":    "; ".join(c.name for c in failed),
                    "diagnosis": explanation,
                },
            ]

        return state

    def _explain_validation(self, state: AgentState, checks: list[ValidationCheck]) -> str:
        """Ask the strong model to summarize validation outcome and suggest fix if needed."""
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a SQL validation expert. "
                    "Summarize validation outcome in one sentence. "
                    "If any check failed, add one actionable SQL fix sentence."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Validation status: {state.validation_status}\n"
                    f"All checks:\n{json.dumps([c.model_dump() for c in checks], indent=2)}\n\n"
                    f"Plan filters: {json.dumps(_plan_filters(state.plan))}"
                ),
            },
        ]
        content, record = llm_router.complete(
            "validator_strong", messages, max_tokens=256
        )
        state.llm_calls = [*state.llm_calls, record.model_dump()]
        state.cost_usd  = round(state.cost_usd + record.cost_usd, 6)
        return content.strip() if content else "Unable to auto-diagnose."
