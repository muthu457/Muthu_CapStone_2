# Security and Governance Controls

- SQL mutation/admin verbs are blocked by policy.
- Only certified semantic-layer tables are allowed.
- Execution occurs only through governed MCP tool contract.
- RLS and PII masking are represented in applied policy metadata.
- Final answer is blocked unless validation status = PASS.
- Audit events are stored in audit_logs/events.jsonl.
