# Three-minute product demonstration

The accompanying narrated video uses screenshots captured from the tested local workspace. It demonstrates the offline mode with real PostgreSQL and MCP execution.

| Time | Screen | Narration |
|---|---|---|
| 0:00–0:30 | Order tracking, tool trace | EverCart receives a hypothetical 1,000 tickets daily. The support assistant integrates with customer-scoped order APIs. Maya asks where her order is; the assistant uses the MCP order tool and returns tracking details. |
| 0:30–1:00 | Policy answer and citation | Knowledge retrieval searches company policy sections. Open the clearance citation to inspect the source. OpenAI mode embeds the same policies in PostgreSQL using pgvector. |
| 1:00–1:30 | Pending return | A customer requests a return for a damaged clearance item. The tool looks up the owned order, retrieves the policy, and validates eligibility. An eligible return remains pending human review. |
| 1:30–1:55 | Review request | The operator reviews the reason and can approve or reject the request. The approval API requires operator authorization. |
| 1:55–2:20 | Approved reference and escalation | Approval creates a simulated return reference. A payment problem opens an engineering escalation. The agent cannot execute the review tool. |
| 2:20–3:00 | Agent observability | Each run records latency, cost, status and tools. Automated scenario tests verify expected behavior. The next pilot would validate real model accuracy, usage and business impact. |

All data and actions in the demo are synthetic. The recorded UI was demonstrated with PostgreSQL, real MCP tool calls and deterministic offline response generation. The OpenAI integration is configurable and requires its own live-mode validation.
