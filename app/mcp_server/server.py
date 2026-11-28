
import json
from typing import Literal

from mcp.server import MCPServer

from app.order_tools import (
    lookup_order as shop_lookup_order,
    track_shipment as shop_track_shipment,
    create_human_escalation as shop_create_human_escalation
)


# Initialise the MCP server
mcp = MCPServer(
    name="ShopSense MCP Server",
    version="1.0.0",
    instructions=(
        "Provides order lookup, shipment tracking, "
        "and human escalation tools for ShopSense."
    )
)


@mcp.tool(
    name="lookup_order",
    description="Retrieve details of a ShopSense customer order."
)
def lookup_order(order_ref: str) -> str:
    """Look up an order using its order reference."""

    result = shop_lookup_order(order_ref)

    return json.dumps(result, ensure_ascii=False, default=str)


@mcp.tool(
    name="track_shipment",
    description="Retrieve shipment tracking information for an order."
)
def track_shipment(order_ref: str) -> str:
    """Track the shipment associated with an order."""

    result = shop_track_shipment(order_ref)

    return json.dumps(result, ensure_ascii=False, default=str)


@mcp.tool(
    name="create_human_escalation",
    description=(
        "Create a human escalation for a customer issue. "
        "Use only when human intervention is required."
    )
)
def create_human_escalation(
    customer_ref: str,
    order_ref: str,
    issue_summary: str,
    escalation_reason: str,
    priority: Literal["medium", "high", "urgent"]
) -> str:
    """Create a human escalation in the ShopSense escalation queue."""

    result = shop_create_human_escalation(
        customer_ref=customer_ref,
        order_ref=order_ref,
        issue_summary=issue_summary,
        escalation_reason=escalation_reason,
        priority=priority
    )

    return json.dumps(result, ensure_ascii=False, default=str)
@mcp.resource("shopsense://context/refund-handling")
def refund_handling_resource() -> str:
    """Read-only context describing ShopSense refund handling."""

    return (
        "ShopSense refund handling: Check refund eligibility before "
        "creating a refund request. Create a request only when the "
        "customer explicitly asks for a refund and eligibility supports it. "
        "If human approval is required, the request remains pending."
    )


if __name__ == "__main__":
    mcp.run()
