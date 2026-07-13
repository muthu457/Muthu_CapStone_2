# Failure Modes and Effects Analysis (FMEA)

## Project
Talk-to-Your-Data Insight Agent (Capstone2_DataAnalyser)

## Purpose
This FMEA identifies major failure modes across the end-to-end system (multi-agent orchestration, governed SQL, validation, HITL, API/UI, and operations), quantifies risk, and defines mitigation actions.

## Scoring
- **Severity (S)**: 1 (none) → 10 (critical impact)
- **Occurrence (O)**: 1 (rare) → 10 (frequent)
- **Detection (D)**: 1 (easy to detect) → 10 (hard to detect)
- **RPN** = S × O × D

## System Scope
- Supervisor graph: Planner → SQL → MCP Execute → Validator → Viz → Narrator (+ retry/HITL)
- FastAPI backend + Streamlit frontend
- MCP tools for schema/metric/readonly SQL
- Guardrails (SQL policy, RLS, PII)
- SQLite persistence + audit logs + traces

---

## FMEA Table

| ID | Component / Function | Failure Mode | Effect on User / System | Likely Causes | Current Controls | S | O | D | RPN | Recommended Actions | Owner |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---|
| FMEA-01 | Supervisor routing | Wrong route after SQL node (premature END) | No result; flow stops early | Incorrect `validation_status` handling | `route_after_sql()` branch logic; status enums | 8 | 3 | 4 | 96 | Add routing unit tests for PASS/FAIL/HITL/NEEDS_CLARIFICATION; assert expected next node in CI | Backend |
| FMEA-02 | SQL agent relevance gate | Over-blocks valid analytics question | False failures; poor UX | Heuristic keyword collision; strict domain-fit prompt | LLM domain-fit explanation and user message | 7 | 4 | 6 | 168 | Add allowlist test set; log false positives; tune prompt + heuristic lists quarterly | Agents |
| FMEA-03 | SQL generation | Invalid SQL syntax / wrong schema refs | Query fails or empty result | Model hallucination; stale schema context | Certified schema fetch; SQL policy checks; fallback templates | 8 | 5 | 4 | 160 | Add pre-execution SQL lint; strengthen deterministic fallback for common intents | Agents |
| FMEA-04 | SQL policy guard | Unsafe SQL bypass | Security/compliance breach | Parser gaps; unhandled statement variants | Blocked mutation verbs; certified-table checks | 10 | 2 | 5 | 100 | Expand policy test corpus (DDL/DML obfuscation); add deny-by-default parser mode | Guardrails |
| FMEA-05 | MCP execution | RLS not applied correctly | Data leakage across scopes | Missing/incorrect user context propagation | Applied policies metadata; query provenance | 10 | 3 | 5 | 150 | Add integration tests with scoped users; fail closed if user context missing | MCP/Backend |
| FMEA-06 | Validator reconciliation | False FAIL/PASS due to aggregation mismatch | Wrong trust outcome | Comparing partial row vs aggregate | Deterministic arithmetic checks; retry loop | 9 | 4 | 4 | 144 | Keep aggregate-over-all-rows logic; add regression tests for grouped results | Agents |
| FMEA-07 | Retry + HITL | HITL queue appears empty despite HITL records | Reviewers cannot act; stalled ops | In-memory queue loss after restart; DB-only HITL rows | Queue endpoint + DB state | 7 | 4 | 5 | 140 | Keep DB-backed queue fallback; add startup consistency check and queue health metric | Backend |
| FMEA-08 | HITL actions | Approve/reject does not persist status | Inconsistent run state | Missing upsert after action | API endpoints for approve/reject/edit | 7 | 3 | 5 | 105 | Enforce persistence in all HITL handlers; add API tests for transitions | Backend |
| FMEA-09 | API status/result endpoints | Result not ready / stale payload served | Empty pages; confusion | Async timing; cache TTL | Status endpoint; UI polling | 6 | 5 | 4 | 120 | Add clearer API error codes/messages; expose `last_updated_at`; tighten UI retry strategy | Backend/UI |
| FMEA-10 | Streamlit session state | No active `question_id` in page | SQL Explorer/Results show blank | Session reset or direct page navigation | `require_question_id()` checks | 5 | 6 | 3 | 90 | Recover latest question from history; provide explicit selector and empty-state guidance | UI |
| FMEA-11 | LLM router | Missing API key or provider outage | Degraded answer quality; fallback paths only | Misconfigured env; transient provider failure | Multi-model fallback; deterministic local fallback | 6 | 5 | 3 | 90 | Add startup diagnostics page for model/key health; alert on sustained fallback mode | Platform |
| FMEA-12 | Cost/latency tracking | Incorrect token/cost accounting | Poor governance reporting | Provider usage fields absent/inconsistent | LLM call record with safe defaults | 4 | 5 | 5 | 100 | Normalize usage extraction per provider; add reconciliation script in eval pipeline | Platform |
| FMEA-13 | SQLite shared store | DB lock contention / write conflicts | Slower responses, failed writes | Concurrent writes from API and services | Timeout config, transactional writes | 7 | 4 | 4 | 112 | Enable WAL mode for local env; add retry on `database is locked`; monitor lock rate | Backend |
| FMEA-14 | Audit logging | Missing or partial audit events | Compliance gap | Unhandled exceptions; file IO issues | Append-only JSONL logging | 8 | 3 | 6 | 144 | Add buffered + fallback logger; periodic integrity check; emit logger health event | Backend |
| FMEA-15 | SSE streaming | Lost progress updates in UI | User perceives hang | Queue unsubscribe timing; network interruptions | Heartbeat events; event history in memory | 5 | 4 | 6 | 120 | Persist step events to DB for recovery; reconnect with last-event cursor | Backend/UI |
| FMEA-16 | Config drift | Inconsistent model/policy values across envs | Non-reproducible behavior | Manual edits in YAML/env | Config files under version control | 6 | 5 | 5 | 150 | Add config validation at startup; environment profile checks in CI | Platform |

---

## Top Priority Risks (by RPN)

1. **FMEA-02** Relevance gate over-blocking valid analytics (`RPN=168`)
2. **FMEA-03** SQL generation quality / schema mismatch (`RPN=160`)
3. **FMEA-05** RLS propagation correctness (`RPN=150`)
4. **FMEA-16** Config drift across environments (`RPN=150`)
5. **FMEA-06 / FMEA-14** Validation integrity and audit completeness (`RPN=144`)

---

## Action Plan (Suggested)

### 0–2 weeks
- Add regression tests for validator aggregation and supervisor routing.
- Add startup config validation (models, policy toggles, required keys).
- Add HITL queue consistency test (in-memory + DB-backed records).

### 2–4 weeks
- Expand SQL policy adversarial test suite (obfuscation, nested statements).
- Implement DB event replay support for SSE reconnect reliability.
- Add operational health panel (LLM fallback rate, HITL queue depth, DB lock count).

### 4–8 weeks
- Introduce structured audit integrity checks and retention/rotation policy.
- Add benchmark dataset for relevance gate precision/recall and track drift.

---

## Review Cadence
- Review FMEA monthly during release planning.
- Re-score after major architecture/config/model changes.
- Record updates alongside ADR changes in docs.

---

## Example Re-Scoring Entry

| Date | ID | Change | Old RPN | New RPN | Evidence |
|---|---|---|---:|---:|---|
| 2026-07-13 | FMEA-10 | SQL Explorer now recovers latest question + selector | 120 | 90 | UI patch in SQL Explorer page |
| 2026-07-13 | FMEA-07 | HITL queue supports DB-backed HITL status lookup | 168 | 140 | Backend queue endpoint enhancement |
