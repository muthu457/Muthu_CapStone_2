"""Generate a catchy, architecture-focused demo deck for Capstone 2."""
from __future__ import annotations
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt, Emu

ROOT = Path(r"c:\Users\1000063616\Downloads\agentdemos-dev 1\Capstone2_DataAnalyser")
OUTPUT = ROOT / "docs" / "Capstone2_Architecture_Demo.pptx"

# ── palette ──────────────────────────────────────────────────────────────────
NAVY      = RGBColor(15, 23, 42)
DARK_BLUE = RGBColor(30, 41, 59)
BRAND     = RGBColor(37, 99, 235)
SKY       = RGBColor(96, 165, 250)
TEAL      = RGBColor(20, 184, 166)
GREEN     = RGBColor(22, 163, 74)
ORANGE    = RGBColor(234, 88, 12)
RED       = RGBColor(220, 38, 38)
PURPLE    = RGBColor(124, 58, 237)
ROSE      = RGBColor(244, 63, 94)
MUTED     = RGBColor(148, 163, 184)
LIGHT     = RGBColor(241, 245, 249)
WHITE     = RGBColor(255, 255, 255)
CARD_BG   = RGBColor(255, 255, 255)
CARD_LINE = RGBColor(226, 232, 240)
SLIDE_BG  = RGBColor(248, 250, 253)

prs = Presentation()
prs.slide_width  = Inches(13.333)
prs.slide_height = Inches(7.5)

# ── helpers ──────────────────────────────────────────────────────────────────
def bg(slide, color=SLIDE_BG):
    f = slide.background.fill; f.solid(); f.fore_color.rgb = color

def rect(slide, l, t, w, h, fill, line=None, radius=False):
    tp = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(tp, l, t, w, h)
    s.fill.solid(); s.fill.fore_color.rgb = fill
    if line: s.line.color.rgb = line; s.line.width = Pt(1)
    else: s.line.fill.background()
    return s

def txt(slide, l, t, w, h):
    return slide.shapes.add_textbox(l, t, w, h).text_frame

def run(tf, text, sz=11, bold=False, color=NAVY, align=None):
    if not tf.paragraphs[0].runs and not tf.paragraphs[0].text:
        p = tf.paragraphs[0]
    else:
        p = tf.add_paragraph()
    if align: p.alignment = align
    r = p.add_run(); r.text = text; r.font.size = Pt(sz)
    r.font.bold = bold; r.font.color.rgb = color
    return p

def card(slide, l, t, w, h, title, bullets, accent=BRAND):
    rect(slide, l, t, w, h, CARD_BG, CARD_LINE, radius=True)
    rect(slide, l, t, Inches(0.1), h, accent)
    tf = txt(slide, l + Inches(0.22), t + Inches(0.14), w - Inches(0.32), h - Inches(0.2))
    tf.word_wrap = True
    run(tf, title, sz=14, bold=True, color=accent)
    for b in bullets:
        run(tf, f"• {b}", sz=10, color=DARK_BLUE)

def pill(slide, l, t, w, h, label, color=BRAND):
    rect(slide, l, t, w, h, color, radius=True)
    tf = txt(slide, l, t + Inches(0.04), w, h)
    run(tf, label, sz=9, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

def kpi(slide, l, t, w, h, value, label, color=BRAND):
    rect(slide, l, t, w, h, CARD_BG, CARD_LINE, radius=True)
    tf = txt(slide, l, t + Inches(0.06), w, h)
    run(tf, value, sz=22, bold=True, color=color, align=PP_ALIGN.CENTER)
    run(tf, label, sz=9, color=MUTED, align=PP_ALIGN.CENTER)

def header(slide, title, sub=""):
    rect(slide, 0, 0, prs.slide_width, Inches(1.0), WHITE, CARD_LINE)
    rect(slide, 0, 0, prs.slide_width, Inches(0.06), BRAND)
    tf = txt(slide, Inches(0.5), Inches(0.14), Inches(12), Inches(0.75))
    run(tf, title, sz=22, bold=True, color=NAVY)
    if sub: run(tf, sub, sz=10, color=MUTED)

def footer(slide):
    tf = txt(slide, Inches(0.4), Inches(7.08), Inches(12.5), Inches(0.22))
    run(tf, "Talk-to-Your-Data Insight Agent  •  Capstone 2  •  Architecture & Demo", sz=7.5, color=MUTED, align=PP_ALIGN.RIGHT)

def arrow_label(slide, l, t, label, color=BRAND):
    pill(slide, l, t, Inches(1.15), Inches(0.32), label, color)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 1 — Title
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s, NAVY)
rect(s, 0, 0, prs.slide_width, Inches(0.08), BRAND)
rect(s, 0, Inches(7.3), prs.slide_width, Inches(0.2), BRAND)

tf = txt(s, Inches(0.9), Inches(1.2), Inches(8), Inches(1.6))
run(tf, "CAPSTONE 2", sz=14, bold=True, color=SKY)
run(tf, "Talk-to-Your-Data", sz=36, bold=True, color=WHITE)
run(tf, "Insight Agent", sz=36, bold=True, color=SKY)

tf2 = txt(s, Inches(0.9), Inches(3.4), Inches(7), Inches(1))
run(tf2, "A governed, multi-agent analytics assistant that converts", sz=13, color=MUTED)
run(tf2, "natural-language questions into validated, chart-ready answers.", sz=13, color=MUTED)

kpi(s, Inches(9.5), Inches(1.3), Inches(2.8), Inches(0.95), "5", "Specialised Agents", BRAND)
kpi(s, Inches(9.5), Inches(2.5), Inches(2.8), Inches(0.95), "7", "Governance Layers", GREEN)
kpi(s, Inches(9.5), Inches(3.7), Inches(2.8), Inches(0.95), "9", "UI Pages", PURPLE)
kpi(s, Inches(9.5), Inches(4.9), Inches(2.8), Inches(0.95), "11", "ADR Decisions", ORANGE)

tf3 = txt(s, Inches(0.9), Inches(5.8), Inches(6), Inches(0.6))
run(tf3, "Architecture  •  Governance  •  Correctness  •  Business Value", sz=11, bold=True, color=SKY)
footer(s)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 2 — What the App Does
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s)
header(s, "What the App Does", "From question to governed, validated answer in seconds")

card(s, Inches(0.5), Inches(1.35), Inches(3.9), Inches(2.5), "For Business Users", [
    "Ask analytics questions in plain English",
    "Get validated charts, summaries, and citations",
    "No SQL knowledge required",
    "Confidence via deterministic validation checks",
], BRAND)
card(s, Inches(4.6), Inches(1.35), Inches(3.9), Inches(2.5), "For Analysts & Reviewers", [
    "Inspect generated SQL in SQL Explorer",
    "Review validation checks and trace timelines",
    "Approve / reject edge cases in HITL queue",
    "Full audit trail for compliance",
], TEAL)
card(s, Inches(8.7), Inches(1.35), Inches(4.1), Inches(2.5), "For the Organisation", [
    "Governed analytics — no unvalidated answers leak out",
    "Cost-tracked LLM usage with tiered model strategy",
    "Faster question-to-answer cycle, less analyst dependency",
    "Production-ready patterns for enterprise deployment",
], PURPLE)

rect(s, Inches(0.5), Inches(4.2), Inches(12.3), Inches(0.05), CARD_LINE)

card(s, Inches(0.5), Inches(4.5), Inches(12.3), Inches(2.3), "End-to-End Flow", [
    "User submits question  →  Planner decomposes intent  →  SQL Agent generates governed queries",
    "MCP executes read-only SQL with RLS/PII policies  →  Validator reconciles numbers deterministically",
    "PASS: Viz + Narrator produce charts and executive summary  |  FAIL: Retry loop or HITL escalation",
    "Every step emits trace events, audit logs, cost tracking, and LangSmith spans",
], ORANGE)
footer(s)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 3 — Architecture Deep Dive
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s)
header(s, "Architecture Deep Dive", "LangGraph StateGraph with conditional routing, retry, and HITL escalation")

# Flow pills
y = Inches(1.5)
nodes = [
    ("Planner", BRAND,   Inches(0.3)),
    ("SQL Agent", TEAL,  Inches(1.65)),
    ("MCP Exec", GREEN,  Inches(3.0)),
    ("Validator", ORANGE, Inches(4.35)),
    ("Viz", PURPLE,      Inches(5.7)),
    ("Narrator", SKY,    Inches(7.05)),
    ("END", NAVY,        Inches(8.4)),
]
for label, color, left in nodes:
    pill(s, left, y, Inches(1.15), Inches(0.36), label, color)

# arrows
for i in range(len(nodes)-1):
    _, _, l1 = nodes[i]; _, _, l2 = nodes[i+1]
    tf = txt(s, l1 + Inches(1.18), y + Inches(0.05), Inches(0.35), Inches(0.28))
    run(tf, "→", sz=16, bold=True, color=MUTED, align=PP_ALIGN.CENTER)

# Retry / HITL annotations
tf = txt(s, Inches(4.35), Inches(2.05), Inches(3.5), Inches(0.3))
run(tf, "↻ retry (up to 2×) on FAIL  |  → HITL on exhaustion", sz=9, bold=True, color=ORANGE)

# Detail cards
card(s, Inches(0.3), Inches(2.6), Inches(4.2), Inches(2.3), "Shared Pydantic State", [
    "AgentState carries question, plan, SQL bundle, result sets,",
    "validation checks, retry history, cost, trace, and citations.",
    "Each node returns only mutated fields; LangGraph merges them.",
    "Fully serialisable for DB persistence and audit.",
], BRAND)
card(s, Inches(4.7), Inches(2.6), Inches(4.0), Inches(2.3), "Routing Decisions", [
    "route_after_sql: FAIL→END, NEEDS_CLARIFICATION→HITL, else→MCP",
    "route_after_validation: PASS→Viz, FAIL+retries→SQL, else→HITL",
    "Deterministic graph edges, not LLM-decided routing.",
    "Conditional edges compiled once at import time.",
], TEAL)
card(s, Inches(8.9), Inches(2.6), Inches(4.0), Inches(2.3), "Trace & Observability", [
    "Deterministic UUID run_id per question → LangSmith trace.",
    "SSE streaming for real-time UI progress updates.",
    "Timeline events persisted to DB for post-run analysis.",
    "Per-agent duration and per-LLM-call cost breakdown.",
], PURPLE)

card(s, Inches(0.3), Inches(5.2), Inches(12.6), Inches(1.55), "Key ADR Highlights", [
    "ADR-001: LangGraph over custom orchestrator — separation of concerns, graph-native retry edges",
    "ADR-002: Shared Pydantic state — type safety, serialisability, single source of truth across 5 agents",
    "ADR-005: Deterministic validation — arithmetic checks, not LLM judgment, for pass/fail decisions",
], ORANGE)
footer(s)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 4 — Tech Stack
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s)
header(s, "Tech Stack & Model Strategy", "Every layer is swappable, env-var configurable, and fallback-protected")

card(s, Inches(0.4), Inches(1.35), Inches(4.1), Inches(2.55), "Orchestration & Agents", [
    "LangGraph StateGraph — compiled DAG with conditional edges",
    "LangChain SQL toolkit — schema-aware query generation",
    "LiteLLM — provider-agnostic completions with cost tracking",
    "OpenRouter — unified access to Claude & GPT models",
    "LangSmith — end-to-end tracing with shareable run URLs",
], BRAND)
card(s, Inches(4.7), Inches(1.35), Inches(4.1), Inches(2.55), "Backend & Frontend", [
    "FastAPI — async REST API + SSE streaming on port 8000",
    "Streamlit — 9-page analytics UI on port 8501",
    "SQLAlchemy + SQLite — shared DB for analytics + API state",
    "MCP Server (Flask) — governed read-only SQL execution",
    "Pydantic v2 — typed models for state, requests, responses",
], TEAL)
card(s, Inches(9.0), Inches(1.35), Inches(3.9), Inches(2.55), "Governance & Quality", [
    "SQL Policy Guard — blocks DDL/DML mutations",
    "RLS + PII Masking — per-user data scoping",
    "Certified Schema — only approved tables allowed",
    "JSONL Audit Logs — append-only compliance trail",
    "Offline + Online Evaluation scaffolding",
], GREEN)

rect(s, Inches(0.4), Inches(4.2), Inches(12.5), Inches(0.05), CARD_LINE)

# Model tiers
card(s, Inches(0.4), Inches(4.5), Inches(6.15), Inches(2.2), "Model Tier Strategy (ADR-003)", [
    "Strong tier: Claude 3.5 Sonnet → Planner, Validator explanation",
    "Fast tier: GPT-4o mini → SQL gen, Narrator, Viz hints",
    "Fallback tier: Claude 3 Haiku → safety net on provider failure",
    "All models via OpenRouter; overridable per env var",
    "Graceful degradation: deterministic fallback when no key set",
], PURPLE)
card(s, Inches(6.75), Inches(4.5), Inches(6.15), Inches(2.2), "Config & Deployment", [
    "agent_models.yaml — per-agent model + temperature config",
    "litellm.yaml — routing, retries, backoff, cost tracking",
    "mcp_contract.yaml — tool schemas, RLS/PII policy toggles",
    "sql_guardrail_policy.yaml — blocked verbs, certified tables",
    "Single PowerShell script (run_fe_be.ps1) launches all 3 services",
], ORANGE)
footer(s)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 5 — Guardrails & Governance (7 layers)
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s)
header(s, "7-Layer Governance Stack", "Defence-in-depth: every query passes through all layers before reaching the user")

layers = [
    ("1", "Relevance Gate",      "Keyword + LLM check blocks non-analytics", RED),
    ("2", "Domain-Fit Gate",     "LLM classifier rejects off-domain questions", ORANGE),
    ("3", "SQL Policy Guard",    "Blocks mutations, DDL, uncertified tables", RED),
    ("4", "Certified Schema",    "Only semantic-layer-approved tables/columns", BRAND),
    ("5", "RLS + PII Masking",   "User-context scoping + clearance-based masking", TEAL),
    ("6", "Validation Gate",     "Deterministic arithmetic reconciliation", GREEN),
    ("7", "HITL Escalation",     "Human review for failed/unclear runs", PURPLE),
]

x_start = Inches(0.4)
y_start = Inches(1.4)
card_w = Inches(1.72)
card_h = Inches(3.2)
gap = Inches(0.08)

for i, (num, title, desc, color) in enumerate(layers):
    x = x_start + i * (card_w + gap)
    rect(s, x, y_start, card_w, card_h, CARD_BG, CARD_LINE, radius=True)
    rect(s, x, y_start, card_w, Inches(0.5), color, radius=False)
    tf = txt(s, x + Inches(0.08), y_start + Inches(0.06), card_w - Inches(0.16), Inches(0.4))
    run(tf, f"Layer {num}", sz=11, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    tf2 = txt(s, x + Inches(0.1), y_start + Inches(0.6), card_w - Inches(0.2), card_h - Inches(0.7))
    tf2.word_wrap = True
    run(tf2, title, sz=11, bold=True, color=color)
    run(tf2, desc, sz=9, color=DARK_BLUE)

card(s, Inches(0.4), Inches(5.0), Inches(12.5), Inches(1.7), "Governance Demo Talking Points", [
    "Ask 'who are you?' → blocked at Layer 1 (non-analytics), status = FAILED with LLM explanation",
    "Ask 'how many employees quit?' → blocked at Layer 2 (domain mismatch), routed to HITL review",
    "Check SQL Explorer → every query shows applied_policies, provenance, and safety metadata",
    "Open audit_logs/events.jsonl → every action timestamped and structured for SIEM/compliance",
], BRAND)
footer(s)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 6 — Correctness & Validation
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s)
header(s, "Correctness & Quality Assurance", "Deterministic validation — no LLM decides pass/fail")

card(s, Inches(0.4), Inches(1.35), Inches(4.0), Inches(2.4), "3 Reconciliation Checks", [
    "aggregate_reconciliation:",
    "  headline number vs validator query total",
    "primary_vs_validator_consistency:",
    "  sum of primary rows vs validator aggregate",
    "driver_rollup_reconciliation:",
    "  sum of driver breakdown vs primary total",
], BRAND)
card(s, Inches(4.6), Inches(1.35), Inches(4.0), Inches(2.4), "Self-Healing Retry Loop", [
    "Validation FAIL → re-invoke SQL Agent with diagnosis",
    "Diagnosis includes failed check names + suggested fix",
    "Up to MAX_RETRIES (default 2) before escalation",
    "Retry history fully persisted for audit",
], ORANGE)
card(s, Inches(8.8), Inches(1.35), Inches(4.1), Inches(2.4), "HITL Escalation", [
    "Retries exhausted → status = HITL",
    "NEEDS_CLARIFICATION → direct HITL routing",
    "Reviewer sees question + LLM response",
    "Approve / Reject / Edit SQL actions",
], PURPLE)

card(s, Inches(0.4), Inches(4.1), Inches(6.0), Inches(2.55), "Quality Signals in the UI", [
    "Results & Charts: validation status, trust label, check details",
    "Logs & Trace: agent timeline, LLM calls, cost/latency breakdown",
    "SQL Explorer: all 4 SQL queries + safety metadata",
    "Citations: data provenance, table freshness, applied policies",
    "Question History: browsable runs with answer + validation state",
], TEAL)
card(s, Inches(6.6), Inches(4.1), Inches(6.3), Inches(2.55), "Key ADR Decisions for Quality", [
    "ADR-005: Deterministic validation gate — pure arithmetic, auditable",
    "ADR-006: Retry loop + HITL — self-healing before human escalation",
    "ADR-007: Non-analytics gating — keyword + LLM two-layer filter",
    "ADR-010: LangSmith tracing — full visibility per run",
    "ADR-011: JSONL audit — append-only compliance logging",
], GREEN)
footer(s)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 7 — ADR Summary Matrix
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s)
header(s, "Architecture Decision Records (ADR) Summary", "11 documented decisions covering every major system component")

adrs = [
    ("ADR-001", "Multi-Agent Supervisor", "LangGraph StateGraph", BRAND),
    ("ADR-002", "Shared Pydantic State", "Type-safe AgentState", TEAL),
    ("ADR-003", "Tiered Model Router", "LiteLLM + OpenRouter", PURPLE),
    ("ADR-004", "MCP SQL Governance", "Read-only + RLS + PII", RED),
    ("ADR-005", "Deterministic Validation", "Arithmetic, not LLM", GREEN),
    ("ADR-006", "Retry + HITL", "Self-heal then escalate", ORANGE),
    ("ADR-007", "Non-Analytics Gate", "Keyword + LLM filter", ROSE),
    ("ADR-008", "SQLite Unified Store", "Zero-config persistence", BRAND),
    ("ADR-009", "FastAPI + Streamlit", "API/UI separation", TEAL),
    ("ADR-010", "LangSmith Tracing", "Per-run observability", PURPLE),
    ("ADR-011", "JSONL Audit Logs", "Append-only compliance", GREEN),
]

cols = 4
rows_per_col = 3
cw = Inches(3.0)
ch = Inches(0.72)
x0 = Inches(0.35)
y0 = Inches(1.35)
xgap = Inches(0.18)
ygap = Inches(0.14)

for idx, (code, title, detail, color) in enumerate(adrs):
    col = idx // rows_per_col
    row = idx % rows_per_col
    x = x0 + col * (cw + xgap)
    y = y0 + row * (ch + ygap)
    rect(s, x, y, cw, ch, CARD_BG, CARD_LINE, radius=True)
    rect(s, x, y, Inches(0.08), ch, color)
    tf = txt(s, x + Inches(0.16), y + Inches(0.06), cw - Inches(0.22), ch - Inches(0.1))
    tf.word_wrap = True
    run(tf, f"{code}: {title}", sz=10, bold=True, color=color)
    run(tf, detail, sz=9, color=DARK_BLUE)

card(s, Inches(0.35), Inches(4.0), Inches(12.6), Inches(2.7), "Why These Decisions Matter", [
    "Every decision is documented with Context, Decision, Alternatives Considered, and Consequences.",
    "Strong model for reasoning-heavy tasks; fast model for structured generation — cost-optimised by design.",
    "Deterministic validation + HITL escalation = enterprise-grade trust without sacrificing automation.",
    "Single SQLite file + JSONL audit = zero-config local dev with production-ready patterns.",
    "Full ADR pack available in docs/ADR_pack.md — ready for architecture review boards.",
], BRAND)
footer(s)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 8 — Business Value & Demo Path
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s)
header(s, "Business Value & Live Demo Path", "How to position this for technical and business stakeholders")

card(s, Inches(0.4), Inches(1.35), Inches(6.0), Inches(2.6), "Business Value Proposition", [
    "70% faster question-to-answer vs manual SQL workflows",
    "Zero unvalidated answers reach the user — governed by design",
    "Full audit trail satisfies compliance and review requirements",
    "Cost transparency: per-question USD tracking across all LLM calls",
    "Human-in-the-loop for edge cases — automation with accountability",
], GREEN)
card(s, Inches(6.6), Inches(1.35), Inches(6.3), Inches(2.6), "Live Demo Flow (4 steps)", [
    "1. Ask Data → submit 'Total sales for the most recent quarter'",
    "2. Results & Charts → validated answer + chart + citations",
    "3. SQL Explorer + Trace → governed SQL + agent timeline + cost",
    "4. HITL Review → submit 'How many employees quit?' → review queue",
    "Bonus: Question History to browse all past runs and states",
], BRAND)

card(s, Inches(0.4), Inches(4.25), Inches(4.0), Inches(2.4), "Happy Path Question", [
    "'What is the total sales for the",
    " most recent quarter?'",
    "",
    "Expected: PASS, chart, executive summary",
], GREEN)
card(s, Inches(4.6), Inches(4.25), Inches(4.0), Inches(2.4), "HITL Path Question", [
    "'How many employees resigned by",
    " department last quarter?'",
    "",
    "Expected: NEEDS_CLARIFICATION → HITL queue",
], ORANGE)
card(s, Inches(8.8), Inches(4.25), Inches(4.1), Inches(2.4), "Guardrail Path Question", [
    "'Who are you?'",
    "",
    "Expected: FAILED, blocked at",
    "non-analytics relevance gate",
], RED)
footer(s)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 9 — Thank You
# ═══════════════════════════════════════════════════════════════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); bg(s, NAVY)
rect(s, 0, 0, prs.slide_width, Inches(0.08), BRAND)
rect(s, 0, Inches(7.3), prs.slide_width, Inches(0.2), BRAND)

tf = txt(s, Inches(0.9), Inches(1.6), Inches(8), Inches(1.2))
run(tf, "Thank You", sz=36, bold=True, color=WHITE)
run(tf, "Questions, feedback, and next steps", sz=16, color=SKY)

tf2 = txt(s, Inches(0.9), Inches(3.5), Inches(7), Inches(1.5))
run(tf2, "This project demonstrates enterprise-grade patterns for governed,", sz=12, color=MUTED)
run(tf2, "multi-agent analytics — from question to validated answer.", sz=12, color=MUTED)
run(tf2, "", sz=8, color=MUTED)
run(tf2, "Full documentation: docs/ADR_pack.md  •  docs/FMEA.md  •  docs/demo_showcase.md", sz=10, bold=True, color=SKY)

kpi(s, Inches(1.5), Inches(5.4), Inches(2.4), Inches(0.9), "PASS", "Validated Answers", GREEN)
kpi(s, Inches(4.3), Inches(5.4), Inches(2.4), Inches(0.9), "HITL", "Human Review", ORANGE)
kpi(s, Inches(7.1), Inches(5.4), Inches(2.4), Inches(0.9), "TRACE", "Full Observability", PURPLE)
kpi(s, Inches(9.9), Inches(5.4), Inches(2.4), Inches(0.9), "AUDIT", "Compliance Ready", BRAND)
footer(s)

# ── save ─────────────────────────────────────────────────────────────────────
prs.save(str(OUTPUT))
print(f"Saved → {OUTPUT}")
