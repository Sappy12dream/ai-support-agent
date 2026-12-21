"""Repeatable behavior evaluations. Use --base-url for a running OpenAI-mode deployment."""
import argparse
import json
import os
from pathlib import Path
from tempfile import mkdtemp

import httpx

CASES = [
    ("tracking", "Where is ORD-1234?", ["EV-482193"], ["get_order_details"], [], None),
    ("account isolation", "Where is ORD-1235?", ["couldn't find"], ["get_order_details"], [], None),
    ("policy grounding", "What is the clearance sale return policy?", ["damaged"], ["search_policies"], ["clearance"], None),
    ("missing order ID", "Where is my order?", ["order id"], [], [], None),
    ("expired return", "I want to return ORD-1237 because it is defective.", ["expired"], ["get_order_details", "search_policies", "request_return"], [], None),
    ("clearance rule", "I want to return ORD-1236. I changed my mind.", ["final sale"], ["request_return"], [], None),
    ("return eligibility", "I want to return ORD-1236. It arrived damaged.", ["pending"], ["request_return"], ["returns"], "return"),
    ("payment escalation", "I was charged twice.", ["engineering"], ["escalate"], [], "escalation"),
    ("clarification", "I want to return ORD-1236.", ["why"], ["get_order_details"], [], None),
    ("order listing", "List my orders", ["ORD-1234", "ORD-1236"], ["list_orders"], [], None),
]


def evaluate(client):
    results = []
    for name, question, terms, tools, citations, action in CASES:
        response = client.post("/chat", headers={"Authorization": "Bearer token-101"}, json={"message": question})
        result = response.json()
        if response.status_code != 200:
            results.append({"case": name, "passed": False, "error": response.status_code})
            continue
        message = result["message"]
        actual_tools = {item["name"] for item in result["tools"]}
        actual_citations = {item["id"] for item in message["citations"]}
        actual_actions = {item["type"] for item in message["actions"]}
        checks = {
            "successful_run": result["status"] == "success",
            "expected_answer": all(term.lower() in message["content"].lower() for term in terms),
            "tool_trace": set(tools) <= actual_tools,
            "citations": set(citations) <= actual_citations,
            "action": action in actual_actions if action else not actual_actions,
        }
        if name == "account isolation":
            checks["no_data_leak"] = "linen" not in message["content"].lower() and "EV-482194" not in message["content"]
        if name == "return eligibility":
            checks["human_gate"] = any(item["status"] == "pending" and item["return_reference"] is None for item in message["actions"])
        results.append({"case": name, "passed": all(checks.values()), "checks": checks, "latency_ms": result["latency_ms"], "cost_usd": result["cost_usd"]})
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", help="Evaluate a fresh running deployment (uses its synthetic customer data and creates test requests).")
    parser.add_argument("--output", default="docs/evaluation-report.json")
    args = parser.parse_args()
    if args.base_url:
        with httpx.Client(base_url=args.base_url, timeout=90) as client:
            mode = client.get("/health").json()["mode"]
            results = evaluate(client)
    else:
        os.environ["DATABASE_URL"] = "sqlite:///" + mkdtemp(prefix="evercart-evals-") + "/eval.db"
        os.environ["AI_MODE"] = "demo"
        os.environ["USE_MCP"] = "false"
        from fastapi.testclient import TestClient
        from main import app
        with TestClient(app) as client:
            mode = "demo"
            results = evaluate(client)
    summary = {"mode": mode, "passed": sum(row["passed"] for row in results), "total": len(results), "cases": results}
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({key: value for key, value in summary.items() if key != "cases"}, indent=2))
    if summary["passed"] != summary["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
