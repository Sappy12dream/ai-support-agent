# Container architecture

```mermaid
C4Container
  title EverCart Support — Containers
  Person(customer, "Customer", "Starts support conversations")
  Person(operator, "Support agent", "Approves eligible returns")
  System_Ext(openai, "OpenAI API", "Responses and semantic embeddings")
  System_Boundary(evercart, "EverCart Support") {
    Container(web, "Support workspace", "Next.js / TypeScript", "Chat, review, policies and observability")
    Container(api, "Support and commerce API", "FastAPI / Python", "Authorization, agent loop and business rules")
    Container(mcp, "Commerce MCP adapter", "Python MCP SDK / stdio", "Discovers and invokes order tools")
    ContainerDb(db, "EverCart database", "PostgreSQL / pgvector", "Orders, policies, messages and traces")
  }
  Rel(customer, web, "Sends and reads messages", "HTTP")
  Rel(operator, web, "Reviews pending returns", "HTTP")
  Rel(web, api, "Proxies authenticated requests", "HTTP/JSON")
  Rel(api, mcp, "Invokes commerce tools", "MCP stdio")
  Rel(mcp, api, "Fetches scoped order data", "HTTP/JSON")
  Rel(api, db, "Reads and persists records", "SQL")
  Rel(api, openai, "Generates answers and vectors", "HTTPS")
  UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

The MCP adapter runs as a subprocess inside the API container. The API injects the customer token into that process, then the adapter calls the regular authenticated commerce endpoints. The model never sets a customer ID or operator credential.
