# Demo Showcase — Talk-to-Your-Data Insight Agent

> A concise walkthrough for live demos, covering architecture, governance, and correctness.

---

## 1. Architecture & Stack

### System Flow

```
User Question
    │
    ▼
┌──────────┐    ┌──────────┐    ┌─────────────┐    ┌───────────┐
│ Planner  │───▶│ SQL Agent│───▶│ MCP Execute │───▶│ Validator │
│ (strong) │    │ (fast)   │    │ (governed)  │    │ (strong)  │
└──────────┘    └──────────┘    └─────────────┘    └─────┬─────┘
                     ▲                                   │
                     │ retry (up to 2×)            PASS? │ FAIL?
                     └───────────────────────────────────┘
                                                         │
                                              ┌──────────┴──────────┐
                                              │                     │
                                         ┌────▼────┐         ┌─────▼─────┐
                                         │  Viz    │         │   HITL    │
                                         │ + Narr. │         │  Review   │
                                         └────┬────┘         └───────────┘
                                              │
                                              ▼
                                      Validated Answer
                                      + Charts + Citations
```

### Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Orchestration | **LangGraph** `StateGraph` | Multi-agent DAG with conditional retry/HITL edges |
| State | **Pydantic** `AgentState` | Typed shared state across all agents |
| LLM Routing | **LiteLLM** via OpenRouter | Tiered model strategy (strong + fast) with fallback |
| SQL Governance | **MCP** tool contract | Read-only execution, RLS, PII masking |
| Backend | **FastAPI** (port 8000) | REST + SSE streaming for real-time status |
| Frontend | **Streamlit** (port 8501) | 9-page analytics UI |
| Storage | **SQLite** (shared) | Analytics data + API state in one file |
| Tracing | **LangSmith** | End-to-end trace per run with cost/latency |
| Audit | **JSONL** append-only log | Every action logged for compliance |

### Model Tiers

| Role | Model | Why |
|---|---|---|
| Planner / Validator | Claude 3.5 Sonnet | Strong reasoning for plan decomposition and validation explanation |
| SQL / Narrator / Viz | GPT-4o mini | Cost-efficient for structured generation and narration |
| Fallback (all) | Claude 3 Haiku | Cheap safety net when primary fails |

---

## 2. Guardrails & Governance

### Defence-in-Depth Layers

```
  ┌─────────────────────────────────────────────┐
  │  1. Relevance Gate (keyword + LLM)          │  ← blocks non-analytics
  ├─────────────────────────────────────────────┤
  │  2. SQL Policy Guard                        │  ← blocks mutations/DDL
  ├─────────────────────────────────────────────┤
  │  3. Certified Schema Only                   │  ← no invented tables
  ├─────────────────────────────────────────────┤
  │  4. Row-Level Security (RLS)                │  ← scoped by user context
  ├─────────────────────────────────────────────┤
  │  5. PII Masking                             │  ← based on clearance level
  ├─────────────────────────────────────────────┤
  │  6. Deterministic Validation Gate           │  ← arithmetic, not LLM
  ├─────────────────────────────────────────────┤
  │  7. HITL Escalation                         │  ← human review when needed
  └─────────────────────────────────────────────┘
```

### Key Controls (Demo Talking Points)

| Control | What to show | Expected outcome |
|---|---|---|
| **Non-analytics blocking** | Ask "who are you?" | Status = FAILED, clear explanation |
| **Out-of-domain blocking** | Ask "how many employees quit?" | Status = FAILED, domain mismatch message |
| **SQL mutation block** | Inject `DROP TABLE` in SQL Explorer | Policy blocks before execution |
| **RLS enforcement** | Check `applied_policies` in trace | Region/BU scope filter visible in metadata |
| **Validation gate** | Submit a valid analytics question | All checks PASS; numbers reconcile |
| **HITL escalation** | Force validation failure (2 retries exhausted) | Question lands in HITL queue for review |
| **Audit trail** | Open `audit_logs/events.jsonl` | Every action timestamped and structured |

---

## 3. Correctness & Quality

### Validation Architecture

The validator uses **deterministic arithmetic** — no LLM decides pass/fail.

| Check | Logic | Tolerance |
|---|---|---|
| `aggregate_reconciliation` | Validator SQL result ≈ expected value | ±1 |
| `primary_vs_validator_consistency` | Sum of primary rows ≈ validator aggregate | ±1 |
| `driver_rollup_reconciliation` | Sum of driver rows = primary total | ±1 |

LLM is used only for generating a human-readable explanation (traceability), never for the pass/fail decision.

### Self-Healing Retry Loop

```
Validator FAIL
    │
    ├─ retry_count < 2  →  Re-invoke SQL agent with diagnosis
    │                       (diagnosis includes failed check names + fix suggestion)
    │
    └─ retry_count ≥ 2  →  Escalate to HITL queue
                            (human reviewer can approve, reject, or edit SQL)
```

### Quality Signals Visible in UI

| Signal | Where to find it |
|---|---|
| Validation status (PASS/FAIL/HITL) | Results & Charts page, top metrics |
| Check details (expected vs actual) | Validation page, expandable checks |
| Retry history with diagnosis | Logs & Trace page, timeline |
| Cost (USD) and latency (ms) | Trace page, top-level metrics |
| LLM call breakdown | Trace page, LLM calls section |
| Applied policies + provenance | SQL Explorer + Citations page |

### Demo Script — Happy Path

1. **Ask**: "Why did margin drop in the Northeast last quarter, and which products drove it?"
2. **Observe**: Status progresses through planner → sql → mcp_execute → validator → viz → narrator
3. **Results**: Executive summary with margin delta, driver bar chart, trend line
4. **Validation**: All 3 checks PASS; numbers reconcile within ±1
5. **Trace**: Full agent timeline, LLM calls with token counts, cost breakdown
6. **SQL Explorer**: See all 4 SQL queries (primary, drivers, trend, validator)

### Demo Script — Guardrail Path

1. **Ask**: "Who are you?"
2. **Observe**: Blocked at relevance gate; status = FAILED
3. **Ask**: "How many employees were fired last year?"
4. **Observe**: Blocked at domain-fit gate; explanation references sales schema mismatch

### Demo Script — HITL Path

1. Force a validation failure (e.g., question targeting data that produces mismatched aggregates)
2. After 2 retries, question appears in HITL queue
3. Open HITL Review page → approve or reject with comments
4. Status transitions to COMPLETED or FAILED accordingly

---

## Quick Reference

| URL | Service |
|---|---|
| http://localhost:8000 | Backend API (FastAPI) |
| http://localhost:8000/docs | Swagger UI |
| http://localhost:8501 | Frontend (Streamlit) |
| http://localhost:9000 | MCP Server |

| Page | Purpose |
|---|---|
| Ask Data | Submit questions |
| Results & Charts | Validated answer + visualisations |
| SQL Explorer | Inspect generated SQL |
| Validation | Check details and status |
| Logs & Trace | Agent timeline, LLM calls, cost |
| Citations | Data provenance and policies |
| HITL Review | Human review queue |
| Evaluation Dashboard | Offline/online metrics |
| Question History | Browse all past runs |
