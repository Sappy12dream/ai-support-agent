from contextlib import asynccontextmanager
from time import perf_counter
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select, func

from agent import Agent
from config import MODEL, OPENAI_ENABLED, USE_MCP
from database import AgentRun, Conversation, Escalation, Message, Policy, ReturnRequest, Session, init_db
from sample import tokens
import services


@asynccontextmanager
async def lifespan(app):
    init_db()
    services.prepare_embeddings()
    yield


app = FastAPI(title="EverCart support API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"], allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])
security = HTTPBearer()


def get_current_customer(credentials: HTTPAuthorizationCredentials = Depends(security)):
    customer = tokens.get(credentials.credentials)
    if customer is None:
        raise HTTPException(401, "Unauthorized")
    return customer


def require_operator(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials.credentials != "operator-demo":
        raise HTTPException(403, "Support agent access required")


@app.get("/health")
def health():
    return {"status": "healthy", "mode": "openai" if OPENAI_ENABLED else "demo", "mcp": USE_MCP}


@app.get("/customer")
def customer(customer_id: str = Depends(get_current_customer)):
    return services.customer_info(customer_id)


@app.get("/orders")
def orders(customer_id: str = Depends(get_current_customer)):
    return services.get_orders(customer_id)


@app.get("/order/{order_id}", include_in_schema=False)
@app.get("/orders/{order_id}")
def get_order(order_id: str, customer_id: str = Depends(get_current_customer)):
    order = services.get_order(customer_id, order_id)
    if order is None:
        raise HTTPException(404, "Order not found")
    return order


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1500, pattern=r"\S")
    conversation_id: str | None = None


def message_dict(message):
    return {"id": message.id, "role": message.role, "content": message.content, "citations": message.citations, "actions": message.actions, "created_at": message.created_at.isoformat()}


def owned_conversation(db, conversation_id, customer_id):
    conversation = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.customer_id == customer_id))
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    return conversation


@app.get("/conversations/{conversation_id}")
def conversation(conversation_id: str, customer_id: str = Depends(get_current_customer)):
    with Session() as db:
        owned_conversation(db, conversation_id, customer_id)
        messages = db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at)).all()
        return [message_dict(message) for message in messages]


@app.post("/chat")
def chat(payload: ChatRequest, credentials: HTTPAuthorizationCredentials = Depends(security), customer_id: str = Depends(get_current_customer)):
    started = perf_counter()
    with Session.begin() as db:
        conversation = owned_conversation(db, payload.conversation_id, customer_id) if payload.conversation_id else Conversation(customer_id=customer_id)
        db.add(conversation)
        db.flush()
        conversation_id = conversation.id
        db.add(Message(conversation_id=conversation_id, role="user", content=payload.message))
        db.flush()
        history = db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.desc()).limit(12)).all()
        history = [message_dict(message) for message in reversed(history)]

    agent = Agent(customer_id, credentials.credentials, conversation_id, payload.message)
    status = "success"
    try:
        answer = agent.respond(history)
    except Exception as exc:
        status = "error"
        agent.error = type(exc).__name__
        ticket = services.escalate(conversation_id, "Agent or tool unavailable", "support")
        agent.actions.append({"type": "escalation", **ticket})
        answer = "I'm having trouble completing your request. I've opened a ticket so our support team can help."
    latency_ms = round((perf_counter() - started) * 1000)
    with Session.begin() as db:
        message = Message(conversation_id=conversation_id, role="assistant", content=answer, citations=list(agent.citations.values()), actions=agent.actions)
        run = AgentRun(conversation_id=conversation_id, model=MODEL if OPENAI_ENABLED else "offline-demo", status=status, latency_ms=latency_ms, input_tokens=agent.input_tokens, output_tokens=agent.output_tokens, embedding_tokens=agent.embedding_tokens, cost_usd=agent.cost, tools=agent.tools, error=agent.error)
        db.add_all([message, run])
        db.flush()
        return {"conversation_id": conversation_id, "message": message_dict(message), "run_id": run.id, "latency_ms": latency_ms, "cost_usd": run.cost_usd, "status": status, "tools": run.tools}


class Feedback(BaseModel):
    helpful: bool


@app.post("/runs/{run_id}/feedback")
def feedback(run_id: str, payload: Feedback, customer_id: str = Depends(get_current_customer)):
    with Session.begin() as db:
        run = db.scalar(select(AgentRun).join(Conversation).where(AgentRun.id == run_id, Conversation.customer_id == customer_id))
        if run is None:
            raise HTTPException(404, "Run not found")
        run.helpful = payload.helpful
        return {"helpful": run.helpful}


@app.get("/policies")
def policies():
    with Session() as db:
        return [{"id": policy.id, "title": policy.title, "content": policy.content} for policy in db.scalars(select(Policy).order_by(Policy.id))]


@app.get("/my-returns")
def my_returns(customer_id: str = Depends(get_current_customer)):
    from database import Order
    with Session() as db:
        rows = db.scalars(select(ReturnRequest).join(Order, ReturnRequest.order_id == Order.id).where(Order.customer_id == customer_id).order_by(ReturnRequest.created_at.desc()))
        return [services.return_dict(row) for row in rows]


@app.get("/admin/returns", dependencies=[Depends(require_operator)])
def returns():
    with Session() as db:
        return [services.return_dict(row) for row in db.scalars(select(ReturnRequest).order_by(ReturnRequest.created_at.desc()))]


class Decision(BaseModel):
    decision: Literal["approved", "rejected"]
    notes: str = Field(default="", max_length=1000)


@app.post("/admin/returns/{request_id}/review", dependencies=[Depends(require_operator)])
def review(request_id: str, payload: Decision):
    try:
        result = services.review_return(request_id, payload.decision, payload.notes)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if result is None:
        raise HTTPException(404, "Return request not found")
    return result


@app.get("/admin/escalations", dependencies=[Depends(require_operator)])
def escalations():
    with Session() as db:
        return [{"id": row.id, "reason": row.reason, "team": row.team, "status": row.status, "created_at": row.created_at.isoformat()} for row in db.scalars(select(Escalation).order_by(Escalation.created_at.desc()))]


@app.get("/admin/metrics", dependencies=[Depends(require_operator)])
def metrics():
    with Session() as db:
        runs = db.scalars(select(AgentRun).order_by(AgentRun.created_at.desc())).all()
        feedback = [run.helpful for run in runs if run.helpful is not None]
        latency = sorted(run.latency_ms for run in runs)
        return {
            "count": len(runs),
            "success_rate": round(sum(run.status == "success" for run in runs) / len(runs) * 100, 1) if runs else None,
            "avg_latency_ms": round(sum(latency) / len(latency)) if latency else None,
            "p95_latency_ms": latency[max(0, (95 * len(latency) + 99) // 100 - 1)] if latency else None,
            "cost_usd": sum(run.cost_usd for run in runs),
            "tokens": sum(run.input_tokens + run.output_tokens + run.embedding_tokens for run in runs),
            "helpful_rate": round(sum(feedback) / len(feedback) * 100, 1) if feedback else None,
            "feedback_count": len(feedback),
            "recent": [{"id": run.id, "status": run.status, "model": run.model, "latency_ms": run.latency_ms, "cost_usd": run.cost_usd, "tools": [tool["name"] for tool in run.tools], "created_at": run.created_at.isoformat()} for run in runs[:12]]
        }
