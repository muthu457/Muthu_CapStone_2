from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI


# Load project-level .env so runtime picks up LangSmith/LiteLLM keys.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=True)

# Optional: use OS certificate store (helps on corporate networks with TLS interception).
if os.getenv("USE_SYSTEM_TRUSTSTORE", "true").lower() == "true":
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        pass

# Compatibility: some LangChain/LangSmith stacks still read LANGCHAIN_TRACING_V2.
if os.getenv("LANGSMITH_TRACING", "").lower() == "true" and not os.getenv("LANGCHAIN_TRACING_V2"):
    os.environ["LANGCHAIN_TRACING_V2"] = "true"


from backend.app.api.routes_hitl import router as hitl_router
from backend.app.api.routes_questions import router as questions_router
from backend.app.db import init_api_tables

# Ensure API tables exist in the shared SQLite DB before serving requests.
init_api_tables()

app = FastAPI(
    title="Talk-to-Your-Data Insight Agent",
    version="0.1.0",
    description="Governed multi-agent analytics with validation gate",
)

app.include_router(questions_router)
app.include_router(hitl_router)


@app.get("/health")
def health() -> dict:
    return {"ok": True}
