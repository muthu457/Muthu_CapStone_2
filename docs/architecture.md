# Architecture

## Runtime flow

Question -> Planner -> SQL -> MCP Execute -> Validator -> (retry loop) -> Visualization -> Narrator

## Key controls

- Read-only SQL only
- Certified tables only
- Validator gate before final answer
- Audit logs for all actions
- HITL queue when validation retries exhausted
