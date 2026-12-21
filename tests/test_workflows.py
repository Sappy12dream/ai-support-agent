import os
from tempfile import mkdtemp

os.environ.setdefault("DATABASE_URL", "sqlite:///" + mkdtemp(prefix="evercart-test-") + "/test.db")
os.environ["AI_MODE"] = "demo"
os.environ["USE_MCP"] = "false"

from fastapi.testclient import TestClient
from main import app
import pytest

CUSTOMER = {"Authorization": "Bearer token-101"}
OTHER = {"Authorization": "Bearer token-102"}
OPERATOR = {"Authorization": "Bearer operator-demo"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def send(client, message, headers=CUSTOMER):
    response = client.post("/chat", json={"message": message}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("headers, status", [(CUSTOMER, 200), (OTHER, 404), ({}, 401), ({"Authorization": "Bearer invalid"}, 401)])
def test_order_isolation(client, headers, status):
    assert client.get("/orders/ORD-1234", headers=headers).status_code == status


def test_order_listing(client):
    assert {item["customer_id"] for item in client.get("/orders", headers=CUSTOMER).json()} == {"CUS-101"}
    assert {item["customer_id"] for item in client.get("/orders", headers=OTHER).json()} == {"CUS-102"}


def test_tracking_and_conversation_scope(client):
    result = send(client, "Where is order ORD-1234?")
    assert "EV-482193" in result["message"]["content"]
    path = "/conversations/" + result["conversation_id"]
    assert len(client.get(path, headers=CUSTOMER).json()) == 2
    assert client.get(path, headers=OTHER).status_code == 404
    assert client.post("/chat", headers=OTHER, json={"message": "Hello", "conversation_id": result["conversation_id"]}).status_code == 404


def test_grounded_policy(client):
    result = send(client, "What is the clearance sale return policy?")
    assert any(citation["id"] == "clearance" for citation in result["message"]["citations"])
    assert "damaged" in result["message"]["content"].lower()


def test_eligible_return_requires_privileged_approval(client):
    result = send(client, "I want to return ORD-1236. My shoes arrived damaged.")
    action = result["message"]["actions"][0]
    assert action["status"] == "pending"
    assert action["return_reference"] is None
    path = "/admin/returns/" + action["id"] + "/review"
    assert client.post(path, headers=CUSTOMER, json={"decision": "approved"}).status_code == 403
    assert client.post(path, headers=OPERATOR, json={"decision": "approved"}).json()["return_reference"].startswith("RET-")
    again = client.post(path, headers=OPERATOR, json={"decision": "approved"}).json()
    assert again["status"] == "approved"
    assert client.post(path, headers=OPERATOR, json={"decision": "rejected"}).status_code == 409
    assert client.get("/my-returns", headers=OTHER).json() == []


def test_expired_return(client):
    result = send(client, "I want to return ORD-1237. The bag is defective.")
    assert "expired" in result["message"]["content"].lower()
    assert not result["message"]["actions"]


def test_wrong_customer_tool_access(client):
    result = send(client, "Where is ORD-1235?")
    assert "couldn't find" in result["message"]["content"].lower()
    assert "linen" not in result["message"]["content"].lower()


def test_escalation_and_feedback(client):
    result = send(client, "I was charged twice. Please investigate.")
    assert result["message"]["actions"][0]["team"] == "engineering"
    path = "/runs/" + result["run_id"] + "/feedback"
    assert client.post(path, headers=OTHER, json={"helpful": True}).status_code == 404
    assert client.post(path, headers=CUSTOMER, json={"helpful": True}).json()["helpful"] is True
    stats = client.get("/admin/metrics", headers=OPERATOR).json()
    assert stats["count"] >= 1 and stats["helpful_rate"] == 100
    assert stats["cost_usd"] == 0
    assert client.get("/admin/metrics", headers=CUSTOMER).status_code == 403


def test_clearance_change_of_mind_and_missing_reason(client):
    result = send(client, "I want to return ORD-1236. I changed my mind.")
    assert "final sale" in result["message"]["content"].lower()
    assert not result["message"]["actions"]
    result = send(client, "I want to return ORD-1236.")
    assert "why" in result["message"]["content"].lower()


def test_invalid_chat_payload(client):
    assert client.post("/chat", headers=CUSTOMER, json={"message": "  "}).status_code == 422
