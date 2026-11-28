
from app.agents.order_agent import run_order_actions_agent

result = run_order_actions_agent(
    customer_message=(
        "Hi, I received my order KW-O-000000, "
        "but the product arrived damaged. "
        "The product has a visible crack. "
        "I want a replacement or a full refund. "
        "Please help me resolve this."
    ),
    customer_id="CUST1001"
)

print(result)
