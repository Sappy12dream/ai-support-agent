# Return request and approval sequence

```mermaid
sequenceDiagram
    actor C as Customer
    participant W as Next.js
    participant A as FastAPI agent
    participant M as MCP order adapter
    participant P as PostgreSQL / pgvector
    actor S as Support operator
    C->>W: Request damaged-item return
    W->>A: POST /chat (customer token)
    A->>P: Store customer message
    A->>M: get_order_details(order_id)
    M->>A: GET /orders/{id} with customer token
    A->>P: Authenticate and read owned order
    A-->>M: Order details
    M-->>A: Tool output
    A->>P: Retrieve relevant policies
    A->>P: Validate window and policy; create pending request
    A->>P: Save answer and agent trace
    A-->>W: Pending request + citations
    W-->>C: Explain human approval required
    S->>W: Review return request
    W->>A: POST review decision (operator token)
    A->>P: Atomically update pending request and issue reference
    A-->>W: Approved return reference
```

A unique order constraint prevents duplicate requests. The review update compares the existing status with pending, so a repeated identical decision returns the original reference and a conflicting decision returns HTTP 409.
