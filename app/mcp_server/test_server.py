
import asyncio
from app.mcp_server.server import mcp


async def main():
    print("TEST 1: Order lookup")

    order_result = await mcp.call_tool(
        "lookup_order",
        {"order_ref": "KW-O-000000"}
    )
    print("Order lookup successful:", not order_result.is_error)

    print("\nTEST 2: Shipment tracking")

    shipment_result = await mcp.call_tool(
        "track_shipment",
        {"order_ref": "KW-O-000000"}
    )
    print("Shipment tracking result:", shipment_result)


if __name__ == "__main__":
    asyncio.run(main())
