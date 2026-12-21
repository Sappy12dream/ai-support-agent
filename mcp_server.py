"""MCP adapter for the authenticated order-management API."""
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("EverCart order management")


def api_get(path):
    base_url = os.environ.get("INTERNAL_API_URL", "http://127.0.0.1:8000")
    token = os.environ["EVERCART_CUSTOMER_TOKEN"]
    request = Request(base_url + path, headers={"Authorization": "Bearer " + token})
    try:
        with urlopen(request, timeout=8) as response:
            return json.load(response)
    except HTTPError as exc:
        if exc.code in (403, 404):
            return {"error": "Order not found in your account"}
        raise


@mcp.tool()
def get_order_details(order_id: str) -> dict:
    """Retrieve one order owned by the authenticated customer."""
    from urllib.parse import quote
    return api_get("/orders/" + quote(order_id, safe=""))


@mcp.tool()
def list_orders() -> list:
    """List the authenticated customer's orders."""
    return api_get("/orders")


@mcp.tool()
def get_customer_details() -> dict:
    """Retrieve the authenticated customer's account details."""
    return api_get("/customer")


if __name__ == "__main__":
    mcp.run(transport="stdio")
