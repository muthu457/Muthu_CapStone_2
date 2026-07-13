"""Shared SQLAlchemy engine pointing to the same local SQLite used by MCP.

Both MCP server (analytic tables: revenue_events, customer_metrics, product_catalog)
and FastAPI backend (api_questions, api_stream_events, api_agent_runs, api_llm_calls)
share one file defined by MCP_SQLITE_PATH in .env.
"""
from __future__ import annotations

import os
from pathlib import Path
from threading import Lock

from sqlalchemy import create_engine, text

_lock = Lock()
_engine = None
_initialized = False


def _resolve_db_path() -> Path:
    raw = os.getenv("MCP_SQLITE_PATH", "")
    if raw:
        p = Path(raw)
        if p.is_absolute():
            return p
        # Resolve relative path against project root
        # db.py lives at backend/app/db.py → parents[2] = project root
        project_root = Path(__file__).resolve().parents[2]
        return (project_root / p).resolve()
    project_root = Path(__file__).resolve().parents[2]
    return project_root / "mcp_server" / "data" / "mcp_local.sqlite3"


def _create_tables(engine) -> None:
    """Create API tracking tables (idempotent – safe to call multiple times)."""
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS api_questions (
                question_id   TEXT PRIMARY KEY,
                status        TEXT NOT NULL DEFAULT 'RUNNING',
                current_step  TEXT NOT NULL DEFAULT 'queued',
                question      TEXT NOT NULL DEFAULT '',
                user_id       TEXT NOT NULL DEFAULT '',
                domain        TEXT NOT NULL DEFAULT '',
                fiscal_period TEXT NOT NULL DEFAULT '',
                payload_json  TEXT NOT NULL DEFAULT '{}',
                created_at    TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS api_stream_events (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id  TEXT NOT NULL,
                step         TEXT NOT NULL DEFAULT '',
                event_json   TEXT NOT NULL DEFAULT '{}',
                event_ts_ms  INTEGER NOT NULL DEFAULT 0,
                event_ts_iso TEXT NOT NULL DEFAULT '',
                created_at   TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS api_agent_runs (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id  TEXT NOT NULL,
                agent        TEXT NOT NULL DEFAULT '',
                start_ts_ms  INTEGER NOT NULL DEFAULT 0,
                end_ts_ms    INTEGER NOT NULL DEFAULT 0,
                duration_ms  INTEGER NOT NULL DEFAULT 0,
                status       TEXT NOT NULL DEFAULT '',
                created_at   TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS api_llm_calls (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id       TEXT NOT NULL,
                agent             TEXT NOT NULL DEFAULT '',
                model             TEXT NOT NULL DEFAULT '',
                prompt_tokens     INTEGER NOT NULL DEFAULT 0,
                completion_tokens INTEGER NOT NULL DEFAULT 0,
                cost_usd          REAL    NOT NULL DEFAULT 0.0,
                latency_ms        INTEGER NOT NULL DEFAULT 0,
                success           INTEGER NOT NULL DEFAULT 1,
                error             TEXT    NOT NULL DEFAULT '',
                created_at        TEXT    NOT NULL DEFAULT (datetime('now'))
            )
        """))


def get_engine():
    """Return (and lazily initialise) the shared SQLite engine."""
    global _engine, _initialized
    if not _initialized:
        with _lock:
            if not _initialized:
                db_path = _resolve_db_path()
                db_path.parent.mkdir(parents=True, exist_ok=True)
                eng = create_engine(
                    f"sqlite:///{db_path}",
                    connect_args={"check_same_thread": False, "timeout": 30},
                    future=True,
                )
                _create_tables(eng)
                _engine = eng
                _initialized = True
    return _engine


def init_api_tables() -> None:
    """Public hook – call at app startup to ensure tables exist."""
    get_engine()
