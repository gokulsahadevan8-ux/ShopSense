
from app.graph.nodes import triage_node


test_state = {
    "ticket_id": "TEST-001",
    "customer_id": "CUST-1001",
    "customer_message": """
    My order ORD-1024 has not arrived.
    Please check its status urgently.
    """
}

result = triage_node(test_state)

print("\nTRIAGE NODE OUTPUT")
print("==================")

for key, value in result.items():
    print(f"{key}: {value}")
