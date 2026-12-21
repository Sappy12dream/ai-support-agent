# EverCart AI support and action agent

An FDE portfolio project for a fictional online retailer. It connects customer support, order data, policy retrieval, human return approval, escalation and agent observability into one working workflow.

![EverCart order lookup](docs/demo-frames/01-order.jpg)

## Customer problem and success criteria

EverCart's illustrative baseline is 1,000 tickets per day and 15 minutes per ticket, equivalent to 250 support staff hours per day. These are scenario assumptions. Proposed customer pilot targets are 40% automated resolution, five-minute average ticket resolution, 95% evaluated answer/task accuracy and a 100% approval gate for returns. Measure the targets against real pilot data before claiming business impact.

## Run the full stack

Prerequisites are Docker Desktop and Docker Compose. From the repository root:

```bash
cp .env.example .env
docker compose up --build
```

- [Customer and support workspace](http://localhost:3001)
- [FastAPI Swagger UI](http://localhost:8001/docs)
- PostgreSQL 17 with pgvector runs in its own container.
- The Next.js server proxies requests to FastAPI; the backend owns database and OpenAI credentials.
- On first launch, the API creates its schema and inserts synthetic customers, orders and policies.

The default offline demo runs with MCP tools and a deterministic agent plus keyword policy retrieval. No OpenAI key is required. All customer data, test tokens, support identity, return references and escalations are synthetic. Return approval creates a reference inside the simulated commerce system. The demo does not send refunds or tickets to a real store.

For an actual LLM and semantic RAG, set `AI_MODE=openai` and `OPENAI_API_KEY` in `.env` and restart the API. The app embeds the policy corpus with `text-embedding-3-small`, retrieves via pgvector cosine distance, calls the configured OpenAI model, and records token usage. Prices are configurable estimates. Never commit your key.

## Exercise the workflows

Open the AI assistant with default customer Maya Patel.

1. Ask **Where is my order ORD-1234?** Expand the tool trace to see `get_order_details` via MCP.
2. Ask **What is the clearance sale return policy?** Open a policy citation.
3. Ask **I want to return ORD-1236. It arrived damaged.** The request remains pending.
4. Open Human review, review the request and approve it. A return reference is created.
5. Ask **I was charged twice.** An engineering escalation appears in the queue.
6. Open Observability to see latency, tool calls, status, tokens, costs and feedback.
7. Switch customers and attempt to access ORD-1234. It is unavailable to the other customer.

Demo bearer tokens are `token-101`, `token-102` and `operator-demo` for the operator API. This portfolio sandbox uses API-level identity and ownership checks; real deployment requires verified user authentication and role-based access control. Treat the demo workspace as synthetic.

## Development and evaluation

Run the offline backend in SQLite for quick development:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

In a second terminal:

```bash
cd web
npm ci
npm run dev
```

For the default local process the UI is at localhost:3000 and API at localhost:8000.

```bash
python -m pytest -q
python evals.py
cd web
npm run typecheck
npm run build
```

The offline evaluation creates an isolated SQLite database. The integration evaluation runs against a fresh synthetic deployment and exercises the actual MCP adapter and PostgreSQL:

```bash
python evals.py --base-url http://127.0.0.1:8001 --output docs/evaluation-report-postgres-mcp.json
```

Run this against fresh demo data, because it creates synthetic return and escalation records. In OpenAI mode it incurs API costs. The expected-outcome checks are deterministic and cover tools, citations, status, responses and action safety. The live LLM quality still needs its own representative evaluation set and human validation.

## Learn and present the project

- [Step-by-step implementation and interview preparation](docs/LEARNING-GUIDE.md)
- [System context](docs/architecture/c4-context.md)
- [Container architecture](docs/architecture/c4-containers.md)
- [Return sequence diagram](docs/architecture/return-sequence.md)
- [Three-minute demo walkthrough](docs/DEMO.md) and [narrated video](docs/evercart-product-demo.mp4)
- [Offline evaluation report](docs/evaluation-report.json)
- [PostgreSQL + MCP evaluation report](docs/evaluation-report-postgres-mcp.json)
- [Deployment guide](docs/DEPLOYMENT.md)

## Stack

Next.js, TypeScript, FastAPI, SQLAlchemy, PostgreSQL, pgvector, OpenAI Responses API, MCP stdio tools, Docker Compose and pytest.
