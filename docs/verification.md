# Verification

Executed against the local project:

- 13 FastAPI/backend tests passed.
- 10 of 10 offline behavior evaluation cases passed.
- 10 of 10 integration evaluation cases passed using real PostgreSQL and the MCP order tools.
- PostgreSQL vector extension was present and a cosine distance query on a temporary synthetic vector returned distance 0.0 for an identical vector. The inserted test vector was rolled back.
- Next.js TypeScript check and production build passed.
- Browser verification covered responsive and desktop layouts, order lookup with MCP trace, policy citation, pending return request, support approval and generated return reference, engineering escalation and observability.
- A real OpenAI key was unavailable. Live LLM generation, embeddings and live model accuracy need separate validation. Offline retrieval uses keywords and the same policy corpus.

Reports: [offline](evaluation-report.json) and [PostgreSQL/MCP](evaluation-report-postgres-mcp.json).
