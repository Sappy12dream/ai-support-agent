# Deployment

## Local deployment

`docker compose up --build` creates Next.js, FastAPI and PostgreSQL/pgvector services. The project-specific database volume retains demo records. The compose configuration binds UI and API ports to localhost.

## Hosted deployment topology

Use a container host that supports Python and Next.js services plus persistent PostgreSQL with pgvector. Deploy the API with the root Dockerfile, the frontend with `web/Dockerfile`, and provision PostgreSQL 17 with the vector extension. Set:

- API: `DATABASE_URL=postgresql+psycopg://...`, `USE_MCP=true`, `INTERNAL_API_URL=http://127.0.0.1:8000`.
- Web: `API_URL` pointing to the private API endpoint.
- Optional live AI: `AI_MODE=openai`, a securely stored `OPENAI_API_KEY`, model and price configuration.

Configure the health check on `/health` and HTTPS at the frontend. The default synthetic identities allow visitors to use synthetic records; verified OIDC/MFA roles and quotas are needed before connecting real customer data. Keep the API private. Use database migrations and a managed backup policy in production. The demo contains no real customer data and does not integrate external monetary operations.

A public cloud deployment depends on a chosen hosting account and any associated infrastructure costs. A locally running deployment is sufficient to exercise all demo workflows.
