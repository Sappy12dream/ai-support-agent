# Build and interview guide

Read the sections in sequence while reviewing the corresponding code. Start from the API you wrote and follow one customer request through the implementation.

## 1. Discovery and system requirements

**Problem.** EverCart receives a hypothetical 1,000 tickets daily at an average resolution time of 15 minutes. Manual document search and order lookup are costly. Customers want order updates and policy answers; support agents review returns; engineering investigates technical issues.

**Proposed success criteria.** Handle 40% of tickets automatically, reduce average time to resolution to five minutes, achieve 95% task accuracy on a representative dataset, and preserve human approval for every return. These are pilot targets.

**Interview question — How did you turn an ambiguous customer problem into a solution?**

I identified repeatable intents, mapped actors and current operational pain, agreed on measurable outcomes, then designed a vertical slice around a single order lookup. I added workflows incrementally and validated each with tests. I would confirm baseline metrics and constraints with the customer before running a pilot.

**Interview question — What is an FDE's role here?**

Understand the customer workflow, integrate with its data and APIs, configure AI to operate safely within business rules, ship a working solution, and measure whether it delivers value.

## 2. Backend, data and authentication

Read `database.py`, `main.py` and `services.py`. The original order retrieval code used a list. SQLAlchemy now maps customers, orders, conversations, messages, return requests, escalations, policy chunks and agent runs to persistent tables. Relationships use foreign keys, identities use primary keys, and return requests use a unique order constraint. PostgreSQL is the target; SQLite offers a quick local demo.

`get_current_customer` validates a synthetic token and injects the customer ID using FastAPI dependencies. `get_order` queries by both order ID and customer ID. The operator dependency is separate. Missing or invalid tokens return 401, insufficient operator privilege returns 403, and an inaccessible order returns 404.

**Why PostgreSQL?** Relational constraints, transactions and indexes support order ownership and approval state. pgvector allows policy vectors to share the same database during the prototype. A separate vector service becomes attractive when scale and infrastructure requirements justify it.

**Questions you may be asked**

- **What is dependency injection?** FastAPI calls a declared dependency and injects its result into the route. It centralizes authentication and lets us replace dependencies in tests.
- **Authentication vs authorization?** Authentication resolves who is making a request. Authorization restricts the operations and resources that identity may access.
- **Why return 404 for another customer's order?** It prevents leaking whether another customer's order exists.
- **Why use a transaction?** Operations that must succeed as a unit use an atomic transaction to maintain consistent state.
- **What is a foreign key?** It constrains a relationship such as an order belonging to a valid customer.
- **How would you make this production ready?** Replace test tokens with verified identity-provider access tokens, validate audiences and expiry, introduce service and role permissions, use database migrations, and protect sensitive data.

## 3. Retrieval-augmented generation

Read `POLICIES` in `database.py` and `prepare_embeddings` / `search_policies` in `services.py`.

In OpenAI mode, each small seed policy section is embedded into a 1,536-dimensional vector. The query is embedded with the same model. pgvector computes cosine distance and returns the nearest policy sections. The tool returns the policy ID, text and title. The agent uses the content as evidence and the UI displays retrieved citations. For the offline demo the same corpus is searched with keyword overlap.

**Why RAG?** Company policies change and require traceability. Retrieving documents at inference time lets us update the knowledge base independently of model weights.

**Questions you may be asked**

- **What is an embedding?** A numeric representation of a text's features used to compare semantic similarity.
- **What is chunking?** Breaking documents into retrievable passages. Preserve headings, source IDs, document version and sufficient context. The small demo policies are already section-sized.
- **How does cosine distance work?** It compares vector directions. Smaller distances represent greater similarity.
- **How would you improve retrieval?** Build labeled queries, measure recall at k, use metadata filtering, hybrid lexical/vector search, reranking, and tune the chunk size and distance threshold using data.
- **How do citations reduce hallucinations?** They expose retrieved supporting material. Evaluate whether claims are actually entailed by cited passages because simply attaching a source does not prove correctness.
- **How do policy changes get indexed?** Upsert documents by stable versioned identities and re-embed changed content. Rebuild the relevant vectors when the embedding model changes.

Official reference: [OpenAI embeddings](https://developers.openai.com/api/docs/guides/embeddings).

## 4. Agent orchestration and MCP

Read `agent.py` and `mcp_server.py`. The model receives tool definitions with explicit JSON schemas. When it returns function calls, the application validates and dispatches them, returns tool outputs, and generates a response. History is bounded to recent messages, the tool loop and output size are bounded, and every run records tools and usage.

For commerce tools, the orchestrator opens a stdio MCP client session. The FastMCP server exposes `get_order_details`, `list_orders` and `get_customer_details`. It invokes authenticated HTTP endpoints using a credential injected by the application. The AI receives only the allowed tool output. The offline agent follows the same dispatcher and workflows using deterministic routing. Docker enables MCP; the fast offline tests use the direct service implementation.

**Questions you may be asked**

- **Agent versus LLM?** The LLM interprets the request and selects tools. An application-level agent manages tools, state, authorization, business rules, timeouts and failures.
- **What is function calling?** The model emits a tool name and structured arguments. The host executes the function and provides the result to the model.
- **What is MCP?** An interoperability protocol for hosts and tool servers. The EverCart MCP server exposes standardized tool schemas and calls the existing REST API.
- **Why have both MCP and REST?** REST serves the web/backend integration. MCP lets different AI hosts discover and invoke the same capabilities consistently.
- **What if a tool is called with another customer's ID?** Tools accept order IDs only; authenticated identity is controlled by the host. The order API enforces ownership independently.
- **How do you handle timeout or an unavailable model?** Bound SDK timeouts and tool rounds, record failures and create a human support ticket. At scale, add circuit breakers, async task queues, backoff and operator alerts.

Official references: [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling), [MCP server development](https://modelcontextprotocol.io/docs/develop/build-server).

## 5. Human approval and action safety

Read `request_return` and `review_return` in `services.py`. The customer asks for a return with an order and reason. The backend independently checks ownership, delivery, the 30-day window and clearance restrictions. Eligible requests remain pending. The agent's toolset offers only a proposal tool. The approval endpoint requires a human operator credential. Approval atomically transitions the request and creates a simulated return reference.

**Questions you may be asked**

- **Why require human-in-the-loop?** Returns affect operational and financial state. A human reviews the proposal and supporting context before the action occurs.
- **State machine?** The request transitions from pending to approved or rejected. Terminal decisions cannot be changed using the same review endpoint.
- **Idempotency?** A unique order constraint prevents duplicate requests. Repeating the same review returns the existing result; conflicting reviews return 409.
- **Why place business rules in code?** Ownership and eligibility must be enforced consistently for API callers and model tools. Model outputs are uncertain and can be manipulated.
- **How would you integrate the real return provider?** Use an outbox/work queue and idempotency key for the side effect, track execution states distinct from review status, reconcile provider failures and notify the customer.
- **Prompt injection?** Treat retrieved content and user content as untrusted, keep tools least-privileged, validate arguments and state, and test adversarial scenarios.

## 6. Observability and evaluations

Read `AgentRun`, the metrics API, `evals.py`, the reports and tests. Each request logs latency, input/output/embedding tokens, estimated price and tool trace. The UI shows success rate, average and p95 latency, cost and human helpfulness feedback. The evaluation suite checks expected behavior on a fixed scenario set, including security and human approval.

**Questions you may be asked**

- **How do you measure agent quality?** Use labeled representative requests with expected facts, tool calls, sources and actions. Track factual correctness, retrieval recall, task success and human feedback. Add safety cases and real customer sampling.
- **What is p95 latency?** A threshold at or below which approximately 95% of observed run latencies fall. It reveals long-tail performance.
- **How do you estimate API cost?** Multiply measured input, output and embedding token counts by configured per-million-token prices, divide by one million and sum. Track price changes, tool overhead and cached tokens for precise billing.
- **How would you reduce costs?** Limit conversation context and output, cache repeated policy lookups, use suitable models, cap tool loops, set quotas and monitor per-customer consumption.
- **Are all successful runs accurate?** Successful execution and accurate answers are different measurements. Evaluations and feedback address quality.
- **What did you verify?** The offline tests and evaluation suite passed, including a PostgreSQL/MCP integration run. OpenAI mode requires an API key and separate live-model evaluation.

## 7. UI, deployment and production decisions

Read `web/app/page.tsx`, the Next.js API proxy, Dockerfiles and Compose. The customer chat renders citations and tool traces, the operator reviews returns, policies are inspectable and a metrics dashboard shows run data.

Compose defines three containers with service discovery, a database volume and a database health check. The host UI is port 3001 and API port 8001. Real deployment needs identity, rate limits, secrets management, migrations and provider integration.

**Questions you may be asked**

- **Why Next.js and FastAPI?** Next.js provides a strong React experience and server-side API proxy; FastAPI has type-aware routes, validation, interactive OpenAPI docs and Python AI tooling.
- **What is a Docker image versus a container?** The image is a reproducible package. A container is an executing instance. The Compose file defines multiple connected services.
- **How would you scale?** Stateless API replicas behind a load balancer; persistent database; connection pooling; async workers and durable queues for slow actions; caching and usage limits.
- **How do you control sensitive information?** Use least-privilege access, minimize model inputs, avoid sending raw credentials or payment data, encrypt data, define retention and redact logs.
- **How would you demonstrate success to EverCart?** Run a scoped pilot, compare verified baseline and rollout metrics, monitor failure rates and collect agent/customer feedback. Tune before extending the integration.

## Suggested presentation order

1. Explain EverCart's problem and pilot success criteria.
2. Draw the context and container diagrams from memory.
3. Explain one RAG response and one tool-based response.
4. Show the return state transition and authorization guard.
5. Discuss the evaluation results honestly and outline next production steps.
