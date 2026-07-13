# Talk-to-Your-Data Insight Agent (Track B)

End-to-end reference implementation for a governed, multi-agent analytics assistant using FastAPI + Streamlit.

## Implemented capabilities

- LangGraph-style supervisor orchestration with agents:
  - Planner
  - SQL
  - Validator
  - Visualization
  - Narrator
- Governed SQL controls:
  - blocked SQL operations
  - certified tables only
  - read-only MCP execution stub
- Validation gate and reconcile loop
- HITL queue + approve/reject/edit SQL actions
- Streamlit 8-page UI
- Audit logs and trace metadata fields
- Config templates for LiteLLM, MCP, guardrails, LangSmith, tolerances
- Offline/online evaluation scaffolding

## Project structure

- `backend/app` FastAPI API and services
- `agents` multi-agent workflow and shared state
- `mcp_client` governed SQL + semantic layer stubs
- `guardrails` SQL policy
- `ui_streamlit` operator/business UI
- `evaluation` offline/online metrics
- `tests` unit/integration/e2e tests
- `config` YAML templates
- `docs` architecture/demo/security docs

## Quickstart

1. Create virtual environment and install dependencies.
2. Run API:
   - `uvicorn backend.app.main:app --reload --port 8000`
3. Run Streamlit:
   - `streamlit run ui_streamlit/Home.py`
4. Open Ask Data page and submit the default prompt.

## API endpoints

- `POST /v1/questions/ask`
- `GET /v1/questions/{id}/status`
- `GET /v1/questions/{id}/result`
- `GET /v1/questions/{id}/sql`
- `GET /v1/questions/{id}/validation`
- `GET /v1/questions/{id}/trace`
- `GET /v1/questions/{id}/events`
- `GET /v1/hitl/queue`
- `POST /v1/hitl/{id}/approve`
- `POST /v1/hitl/{id}/reject`
- `POST /v1/hitl/{id}/edit-sql`

## Notes

- This repository is production-oriented scaffolding with mocked MCP execution results.
- Replace `mcp_client/tools/sql_execute.py` with real MCP calls for deployment.
- Replace simple deterministic agents with full LangGraph/LangChain + LiteLLM integration per environment.
