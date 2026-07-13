# Architecture Decision Records (ADR) Pack

## Talk-to-Your-Data Insight Agent — Capstone 2

---

## Purpose

This ADR pack captures the key architectural decisions made during the design and implementation of the **Talk-to-Your-Data Insight Agent** — a governed, multi-agent analytics assistant that converts natural-language business questions into validated, chart-ready answers.

Each ADR follows a consistent structure so reviewers, auditors, and future maintainers can understand **why** a decision was made, **what** alternatives were considered, and **what** consequences follow.

---

## ADR Structure (Template)

Every ADR in this pack follows this format:

| Section | Description |
|---|---|
| **Title** | Short, descriptive name |
| **Status** | Accepted / Proposed / Superseded |
| **Context** | The problem or situation that prompted the decision |
| **Decision** | What was decided |
| **Alternatives Considered** | Other options evaluated |
| **Consequences** | Trade-offs, risks, and benefits |

---

## ADR-001: Multi-Agent Supervisor Architecture (LangGraph)

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-15 |

### Context

The system must decompose a natural-language analytics question into a structured plan, generate governed SQL, execute it, validate results, produce visualisations, and narrate a final answer. A monolithic approach would tightly couple concerns and make retry/escalation logic brittle.

### Decision

Adopt a **multi-agent supervisor pattern** implemented with LangGraph's `StateGraph`. Five specialised agents communicate through a shared Pydantic `AgentState`:

```
START → Planner → SQL → MCP Execute → Validator
                              ↑  (retry loop)
Validator → [PASS]            → Viz → Narrator → END
Validator → [FAIL + retries]  → SQL  (retry)
Validator → [FAIL + exhausted]→ HITL → END
SQL       → [policy FAIL]    → END   (immediate block)
```

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| Single monolithic chain | No retry/branching; hard to audit per-step |
| LangChain sequential chain | Lacks conditional routing and shared state merging |
| Custom event-loop orchestrator | Reinvents state management solved by LangGraph |

### Consequences

- **Positive**: Clear separation of concerns; each agent is independently testable; retry and HITL escalation are graph edges, not ad-hoc code.
- **Negative**: Requires LangGraph dependency; debugging graph routing requires trace tooling (mitigated by LangSmith integration).

---

## ADR-002: Shared Pydantic State (`AgentState`)

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-15 |

### Context

Agents need to pass structured data (SQL bundles, result sets, validation checks, cost tracking) between nodes without losing type safety.

### Decision

Define a single `AgentState(BaseModel)` with typed fields covering every agent's inputs and outputs:

```python
class AgentState(BaseModel):
    question: str
    question_id: str
    user_context: UserContext
    plan: Dict[str, Any]
    sql_bundle: Dict[str, str]
    result_sets: Dict[str, List[Dict[str, Any]]]
    validation_checks: List[ValidationCheck]
    validation_status: Literal["PENDING", "PASS", "FAIL", "HITL", "NEEDS_CLARIFICATION"]
    retry_count: int
    final_answer: Dict[str, Any]
    cost_usd: float
    latency_ms: int
    llm_calls: List[Dict[str, Any]]
    # ... additional fields
```

Each node returns only the fields it mutates; LangGraph merges them into state.

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| Dict-based state | No type safety; easy to introduce silent bugs |
| Per-agent input/output models | Adds coupling at every node boundary |

### Consequences

- **Positive**: Type checking catches mismatches early; state is serialisable for audit and persistence.
- **Negative**: State class grows as agents evolve; mitigated by namespaced field groups.

---

## ADR-003: LiteLLM Router with Tiered Model Strategy

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-18 |

### Context

Different agents have different quality/cost/latency requirements. The planner and validator need strong reasoning (Claude 3.5 Sonnet); SQL generation and narration can use cheaper, faster models (GPT-4o mini).

### Decision

Implement a `LiteLLMRouter` singleton that:

1. Maps agent aliases to primary + fallback model strings via env vars.
2. Routes all calls through LiteLLM for provider-agnostic completions.
3. Records per-call token usage and USD cost in `LLMCallRecord`.
4. Falls back gracefully to deterministic agent paths when no API key is configured.

**Model tiers (via OpenRouter):**

| Alias | Primary Model | Fallback |
|---|---|---|
| `planner_strong` | `openrouter/anthropic/claude-3.5-sonnet` | `openrouter/anthropic/claude-3-haiku` |
| `validator_strong` | `openrouter/anthropic/claude-3.5-sonnet` | `openrouter/anthropic/claude-3-haiku` |
| `sql_fast` | `openrouter/openai/gpt-4o-mini` | `openrouter/anthropic/claude-3-haiku` |
| `narrator_cheap` | `openrouter/openai/gpt-4o-mini` | `openrouter/anthropic/claude-3-haiku` |

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| Direct OpenAI SDK calls | Locks to one provider; no fallback chain |
| LangChain ChatModel per agent | Harder to centralise cost tracking and retry logic |
| Single model for all agents | Over-provisioning cost or under-provisioning quality |

### Consequences

- **Positive**: Cost-optimised; provider-agnostic; env-var overridable per deployment.
- **Negative**: LiteLLM adds a dependency; model pricing must be kept current.

---

## ADR-004: Governed SQL Execution via MCP Contract

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-20 |

### Context

SQL generated by LLMs can be unsafe (mutations, PII exposure, unauthorised data access). A governance layer is required between SQL generation and execution.

### Decision

All SQL execution goes through a **Model Context Protocol (MCP)** tool contract with three layers:

1. **SQL Policy Guard** — blocks mutation verbs (`INSERT`, `UPDATE`, `DELETE`, `DROP`, etc.) and uncertified tables.
2. **Row-Level Security (RLS)** — filters data based on `UserContext` (region scope, business unit scope).
3. **PII Masking** — applies masking policy based on user's `pii_clearance` level.

MCP contract tools:

```yaml
tools:
  execute_readonly_sql:
    input: [sql, user_context, query_tags]
    output: [rows, runtime_ms, row_count, applied_policies, provenance]
policies:
  enforce_rls: true
  enforce_pii: true
  readonly_only: true
```

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| Trust LLM to generate safe SQL | Unreliable; prompt injection risk |
| Database-level RLS only | Doesn't cover PII masking or SQL mutation blocking at app layer |
| No governance layer | Unacceptable for enterprise deployment |

### Consequences

- **Positive**: Defence-in-depth; every query has provenance and applied-policy metadata; audit-ready.
- **Negative**: Adds latency per query (~5–15 ms); requires MCP server to be running.

---

## ADR-005: Deterministic Validation Gate (No LLM in Pass/Fail)

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-22 |

### Context

Validation of query results must be trustworthy. If an LLM decides pass/fail, the gate itself becomes non-deterministic and unauditable.

### Decision

The `ValidatorAgent` uses **pure arithmetic reconciliation** for all pass/fail checks:

| Check | Logic |
|---|---|
| `aggregate_reconciliation` | `|expected - actual| ≤ tolerance` |
| `primary_vs_validator_consistency` | Sum of all primary rows vs validator aggregate |
| `driver_rollup_reconciliation` | Sum of driver rows = primary aggregate |

LLM is used **only** for generating a human-readable explanation of the validation outcome (traceability), never for the pass/fail decision.

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| LLM-based validation | Non-deterministic; hard to audit; could hallucinate a PASS |
| No validation | Unacceptable — users would see unverified numbers |

### Consequences

- **Positive**: Deterministic, auditable, reproducible results; explanation adds human-friendly context.
- **Negative**: Cannot catch semantic errors (e.g., wrong metric); mitigated by certified schema and metric definitions.

---

## ADR-006: Retry Loop with HITL Escalation

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-22 |

### Context

SQL generation can produce queries that fail validation. The system needs a self-healing mechanism before escalating to humans.

### Decision

When validation fails:

1. **Retry** — re-invoke the SQL agent with diagnosis from the failed validation (up to `MAX_RETRIES=2`).
2. **Escalate to HITL** — if retries are exhausted, set `validation_status = "HITL"` and add the question to the HITL review queue.
3. **HITL actions** — reviewers can approve, reject, or edit SQL via API endpoints.

```
Validator FAIL + retry_count < MAX_RETRIES → SQL (retry with diagnosis)
Validator FAIL + retry_count ≥ MAX_RETRIES → HITL → END
```

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| No retry — fail immediately | Wastes runs that could self-correct with diagnosis |
| Unlimited retries | Risk of infinite loops and cost escalation |
| No HITL — auto-fail | Loses business-critical queries that need human judgement |

### Consequences

- **Positive**: Self-healing for transient SQL issues; human oversight for edge cases; retry history is fully auditable.
- **Negative**: Retries add latency; HITL queue requires operational process.

---

## ADR-007: Non-Analytics Question Gating

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-25 |

### Context

Users may ask non-analytics questions (e.g., "who are you?", "write an email") that cannot be answered with SQL. These must be blocked early to avoid wasting LLM and compute resources.

### Decision

Two-layer relevance gate in the SQL Agent:

1. **Keyword gate** — a fast heuristic check against known non-analytics patterns (greetings, chitchat, off-topic requests).
2. **LLM domain-fit gate** — if the keyword gate doesn't catch it, an LLM classifies whether the question maps to the configured analytics domain and schema.

Blocked questions receive `validation_status = "FAIL"` and a user-facing explanation message.

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| No gate — let SQL agent try | Wastes tokens generating SQL for "hello" |
| Keyword gate only | Misses subtle off-domain questions (e.g., HR questions on a sales schema) |
| LLM gate only | Adds latency for obviously non-analytics inputs |

### Consequences

- **Positive**: Fast rejection of obvious non-analytics; accurate rejection of subtle off-domain via LLM.
- **Negative**: Keyword list requires maintenance; LLM gate adds one extra call for borderline questions.

---

## ADR-008: SQLite as Unified Local Data Store

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-18 |

### Context

The project needs a lightweight data store for both analytical data (MCP server) and API operational state (question records, agent runs, LLM call logs).

### Decision

Use a **single SQLite file** (`mcp_server/data/mcp_local.sqlite3`) shared by:

- **MCP server** — analytic tables (`revenue_events`, `customer_metrics`, `product_catalog`).
- **FastAPI backend** — operational tables (`api_questions`, `api_stream_events`, `api_agent_runs`, `api_llm_calls`).

Tables are created idempotently at startup via `init_api_tables()`.

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| PostgreSQL | Over-provisioned for local dev/demo; requires separate service |
| Separate SQLite files per service | Complicates deployment; harder to query cross-service |
| In-memory only | No persistence across restarts |

### Consequences

- **Positive**: Zero-config; single file to back up; works on any OS.
- **Negative**: Not suitable for production concurrent writes; WAL mode and timeout=30s mitigate dev-scale contention.

---

## ADR-009: FastAPI + Streamlit Split Architecture

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-15 |

### Context

The system needs both a programmatic API (for integrations, testing, evaluation) and a rich interactive UI (for business users and demos).

### Decision

- **Backend**: FastAPI on port 8000 — RESTful API with SSE streaming for real-time status.
- **Frontend**: Streamlit on port 8501 — multi-page UI with 9 pages covering Ask Data, Results/Charts, SQL Explorer, Validation, Logs/Trace, Citations, HITL Review, Evaluation Dashboard, and Question History.

The Streamlit UI communicates exclusively through the FastAPI API (no direct DB access).

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| Streamlit only (no API) | Cannot support headless evaluation, CI/CD testing, or third-party integrations |
| React + FastAPI | Higher frontend complexity; Streamlit is faster for data-centric demos |
| Gradio | Less flexible for multi-page enterprise layouts |

### Consequences

- **Positive**: Clean API/UI separation; API is independently testable; Streamlit enables rapid UI iteration.
- **Negative**: Two processes to manage (mitigated by `run_fe_be.ps1` launcher script).

---

## ADR-010: LangSmith Tracing Integration

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-20 |

### Context

Multi-agent systems are hard to debug without end-to-end tracing. Each run involves multiple LLM calls across multiple agents.

### Decision

Integrate LangSmith tracing via:

1. A deterministic `run_id` (UUID) assigned per question run and stored as `trace_id` in `AgentState`.
2. `RunnableConfig` passed to LangGraph's `stream()` method, enabling automatic node-level trace capture.
3. Per-agent LLM calls decorated with `@traceable` for fine-grained spans.

Tracing activates automatically when `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` are set.

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| Custom logging only | No visual trace UI; harder to correlate multi-agent flows |
| OpenTelemetry | More generic; LangSmith is purpose-built for LLM agent traces |
| No tracing | Unacceptable for debugging and audit |

### Consequences

- **Positive**: Full visibility into agent execution, token usage, and latency per node; shareable trace URLs.
- **Negative**: Requires LangSmith account for cloud traces; local-only mode available as fallback.

---

## ADR-011: Audit Logging to JSONL

| Field | Detail |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-06-20 |

### Context

Every significant system action (question received, HITL approved/rejected, policy applied) must be auditable for governance and compliance.

### Decision

Append-only JSONL file (`audit_logs/events.jsonl`) with structured events:

```json
{"event": "question_received", "data": {...}, "timestamp": "..."}
{"event": "hitl_approved", "data": {"question_id": "...", "reviewer": "..."}, "timestamp": "..."}
```

### Alternatives Considered

| Alternative | Reason Rejected |
|---|---|
| Database table only | JSONL is simpler to ship to SIEM/log aggregators |
| No audit | Non-compliant for enterprise analytics systems |

### Consequences

- **Positive**: Immutable, append-only; easy to ingest into external log systems; human-readable.
- **Negative**: File rotation not yet implemented (acceptable for demo scale).

---

## Summary Matrix

| ADR | Decision | Key Driver |
|---|---|---|
| ADR-001 | LangGraph multi-agent supervisor | Separation of concerns, retry/HITL routing |
| ADR-002 | Shared Pydantic `AgentState` | Type safety, serialisability |
| ADR-003 | LiteLLM tiered model router | Cost optimisation, provider flexibility |
| ADR-004 | MCP governed SQL execution | Security, RLS, PII masking |
| ADR-005 | Deterministic validation gate | Auditability, trust |
| ADR-006 | Retry loop + HITL escalation | Self-healing, human oversight |
| ADR-007 | Non-analytics question gating | Resource efficiency, UX clarity |
| ADR-008 | SQLite unified local store | Zero-config, simplicity |
| ADR-009 | FastAPI + Streamlit split | API/UI separation, testability |
| ADR-010 | LangSmith tracing | Observability, debugging |
| ADR-011 | JSONL audit logging | Governance, compliance |
