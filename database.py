from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


def now():
    return datetime.now(timezone.utc)


def identifier():
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    email: Mapped[str] = mapped_column(String, unique=True)


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    product: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String)
    purchased_at: Mapped[date] = mapped_column(Date)
    delivered_at: Mapped[date | None] = mapped_column(Date)
    estimated_delivery: Mapped[date | None] = mapped_column(Date)
    tracking_number: Mapped[str | None] = mapped_column(String)
    clearance: Mapped[bool]


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=identifier)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=identifier)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    role: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSON, default=list)
    actions: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Policy(Base):
    __tablename__ = "policy_chunks"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list | None] = mapped_column(Vector(1536).with_variant(JSON(), "sqlite"), nullable=True)


class ReturnRequest(Base):
    __tablename__ = "return_requests"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=identifier)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), unique=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"))
    reason: Mapped[str] = mapped_column(String)
    details: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[str | None] = mapped_column(String)
    review_notes: Mapped[str | None] = mapped_column(Text)
    return_reference: Mapped[str | None] = mapped_column(String, unique=True)


class Escalation(Base):
    __tablename__ = "escalations"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=identifier)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    reason: Mapped[str] = mapped_column(Text)
    team: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=identifier)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    model: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String)
    latency_ms: Mapped[int] = mapped_column(Integer)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    embedding_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0)
    tools: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(String)
    helpful: Mapped[bool | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


POLICIES = [
    ("returns", "Returns & refunds", "EverCart accepts returns within 30 calendar days of delivery. Products must be in their original condition unless damaged or defective. A support agent must approve a return before a return reference is created. Refunds are typically processed 5–7 business days after the returned item is received."),
    ("clearance", "Clearance sales", "Clearance sale items are final sale unless the item arrived damaged or defective. The same 30-day return window and human approval requirement apply to these exceptions."),
    ("shipping", "Shipping & tracking", "Standard shipping takes 3–5 business days. Tracking is available after shipment. If an order is missing or its status has not updated for more than 48 hours, contact support so the issue can be investigated."),
    ("damage", "Damaged or defective products", "Report damage or defects within 30 days of delivery and provide the order number and a description of the issue. Support may request a photo. A support agent reviews each eligible return request."),
    ("payments", "Payments & billing", "EverCart accepts major credit and debit cards. Duplicate charges and payment errors require investigation by the support engineering team. Never share full payment card details in chat."),
]


def init_db():
    if engine.dialect.name == "postgresql":
        with engine.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    with Session.begin() as db:
        if db.get(Customer, "CUS-101") is not None:
            return
        db.add_all([
            Customer(id="CUS-101", name="Maya Patel", email="maya@example.test"),
            Customer(id="CUS-102", name="Alex Green", email="alex@example.test"),
        ])
        today = date.today()
        db.add_all([
            Order(id="ORD-1234", customer_id="CUS-101", product="Canvas weekender", status="shipped", purchased_at=today-timedelta(days=4), estimated_delivery=today+timedelta(days=2), tracking_number="EV-482193", clearance=False),
            Order(id="ORD-1235", customer_id="CUS-102", product="Linen shirt", status="shipped", purchased_at=today-timedelta(days=3), estimated_delivery=today+timedelta(days=3), tracking_number="EV-482194", clearance=False),
            Order(id="ORD-1236", customer_id="CUS-101", product="Trail sneakers", status="delivered", purchased_at=today-timedelta(days=7), delivered_at=today-timedelta(days=2), clearance=True),
            Order(id="ORD-1237", customer_id="CUS-101", product="Everyday backpack", status="delivered", purchased_at=today-timedelta(days=50), delivered_at=today-timedelta(days=45), clearance=False),
            Order(id="ORD-1238", customer_id="CUS-102", product="Travel mug", status="delivered", purchased_at=today-timedelta(days=8), delivered_at=today-timedelta(days=3), clearance=False),
        ])
        db.add_all([Policy(id=key, title=title, content=content) for key, title, content in POLICIES])
