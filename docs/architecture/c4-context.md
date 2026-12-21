# System context

EverCart consolidates support questions, authenticated account data and return decisions for a fictional store.

```mermaid
C4Context
  title EverCart Support — System Context
  Person(customer, "Customer", "Asks questions and requests returns")
  Person(operator, "Support agent", "Reviews pending returns")
  Person(engineer, "Support engineer", "Investigates escalated issues")
  System(evercart, "EverCart Support", "Answers and manages commerce support")
  System_Ext(openai, "OpenAI API", "Generates responses and embeddings")
  Rel(customer, evercart, "Sends questions", "HTTPS")
  Rel(operator, evercart, "Reviews return requests", "HTTPS")
  Rel(engineer, evercart, "Investigates escalations", "HTTPS")
  Rel(evercart, openai, "Requests completions and embeddings", "HTTPS")
  UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

The commerce store and engineering support queue are simulated inside EverCart. The external AI service is optional in the offline demo.
