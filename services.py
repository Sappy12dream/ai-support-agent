import re
from datetime import date

from openai import OpenAI
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from config import EMBEDDING_MODEL, OPENAI_ENABLED
from database import Customer, Order, Policy, ReturnRequest, Escalation, Session, now


def serialize_order(order):
    return {
        "order_id": order.id,
        "customer_id": order.customer_id,
        "product": order.product,
        "status": order.status,
        "purchased_at": str(order.purchased_at),
        "delivered_at": str(order.delivered_at) if order.delivered_at else None,
        "estimated_delivery": str(order.estimated_delivery) if order.estimated_delivery else None,
        "tracking_number": order.tracking_number,
        "clearance": order.clearance,
    }


def customer_info(customer_id):
    with Session() as db:
        customer = db.get(Customer, customer_id)
        return {"customer_id": customer.id, "name": customer.name}


def get_orders(customer_id):
    with Session() as db:
        orders = db.scalars(select(Order).where(Order.customer_id == customer_id).order_by(Order.id)).all()
        return [serialize_order(order) for order in orders]


def get_order(customer_id, order_id):
    with Session() as db:
        order = db.scalar(select(Order).where(Order.id == order_id.upper(), Order.customer_id == customer_id))
        return serialize_order(order) if order else None


def prepare_embeddings():
    if not OPENAI_ENABLED:
        return
    with Session.begin() as db:
        if db.bind.dialect.name != "postgresql":
            raise RuntimeError("OpenAI mode requires PostgreSQL with pgvector")
        policies = db.scalars(select(Policy).where(Policy.embedding.is_(None))).all()
        if policies:
            response = OpenAI(timeout=20, max_retries=1).embeddings.create(
                model=EMBEDDING_MODEL, input=[policy.content for policy in policies]
            )
            for item in response.data:
                policies[item.index].embedding = item.embedding


def search_policies(query, limit=3):
    with Session() as db:
        embedding_tokens = 0
        if OPENAI_ENABLED:
            response = OpenAI(timeout=12, max_retries=0).embeddings.create(model=EMBEDDING_MODEL, input=query)
            embedding_tokens = response.usage.total_tokens
            distance = Policy.embedding.cosine_distance(response.data[0].embedding)
            rows = db.execute(select(Policy, distance.label("distance")).where(Policy.embedding.is_not(None)).order_by(distance).limit(limit)).all()
            matches = [policy for policy, score in rows if score < 0.65]
        else:
            # Offline demo retrieval searches the same policy corpus by keyword overlap.
            words = set(re.findall(r"[a-z]{3,}", query.lower()))
            stop_words = {"the", "and", "what", "can", "how", "for", "this", "with", "would", "have", "please", "you", "are"}
            words -= stop_words
            policies = db.scalars(select(Policy)).all()
            ranked = sorted(policies, key=lambda policy: len(words & set(re.findall(r"[a-z]{3,}", (policy.title + " " + policy.content).lower()))), reverse=True)
            matches = [policy for policy in ranked[:limit] if words & set(re.findall(r"[a-z]{3,}", (policy.title + " " + policy.content).lower()))]
        return [{"id": policy.id, "title": policy.title, "content": policy.content} for policy in matches], embedding_tokens


def return_dict(request):
    return {key: getattr(request, key) for key in ("id", "order_id", "reason", "details", "status", "reviewed_by", "review_notes", "return_reference")} | {"created_at": request.created_at.isoformat()}


def request_return(customer_id, conversation_id, order_id, reason, details):
    with Session.begin() as db:
        order = db.scalar(select(Order).where(Order.id == order_id.upper(), Order.customer_id == customer_id))
        if not order:
            return {"status": "ineligible", "message": "Order not found in your account."}
        if order.status != "delivered" or not order.delivered_at:
            return {"status": "ineligible", "message": "The order must be delivered before a return can be requested."}
        if (date.today() - order.delivered_at).days > 30:
            return {"status": "ineligible", "message": "The 30-day return window has expired."}
        if reason not in {"damaged", "defective", "changed_mind"}:
            return {"status": "needs_information", "message": "Please tell us whether the item is damaged, defective or you changed your mind."}
        if order.clearance and reason not in {"damaged", "defective"}:
            return {"status": "ineligible", "message": "Clearance purchases are final sale unless damaged or defective."}
        if not details.strip():
            return {"status": "needs_information", "message": "Please provide details about the reason for the return."}
        existing = db.scalar(select(ReturnRequest).where(ReturnRequest.order_id == order.id))
        if existing:
            return return_dict(existing)
        request = ReturnRequest(order_id=order.id, conversation_id=conversation_id, reason=reason, details=details)
        try:
            with db.begin_nested():
                db.add(request)
                db.flush()
        except IntegrityError:
            request = db.scalar(select(ReturnRequest).where(ReturnRequest.order_id == order.id))
        return return_dict(request)


def review_return(request_id, decision, notes):
    with Session.begin() as db:
        existing = db.get(ReturnRequest, request_id)
        if not existing:
            return None
        if existing.status == decision:
            return return_dict(existing)
        if existing.status != "pending":
            raise ValueError("This return has already been reviewed.")
        reference = "RET-" + request_id[:8].upper() if decision == "approved" else None
        result = db.execute(update(ReturnRequest).where(ReturnRequest.id == request_id, ReturnRequest.status == "pending").values(
            status=decision, reviewed_at=now(), reviewed_by="demo-support-agent", review_notes=notes, return_reference=reference
        ))
        db.refresh(existing)
        if result.rowcount != 1 and existing.status != decision:
            raise ValueError("This return has already been reviewed.")
        return return_dict(existing)


def escalate(conversation_id, reason, team="support"):
    with Session.begin() as db:
        existing = db.scalar(select(Escalation).where(Escalation.conversation_id == conversation_id, Escalation.status == "open", Escalation.team == team))
        if existing:
            return {"id": existing.id, "team": existing.team, "status": existing.status}
        ticket = Escalation(conversation_id=conversation_id, reason=reason[:500], team=team)
        db.add(ticket)
        db.flush()
        return {"id": ticket.id, "team": team, "status": "open"}
