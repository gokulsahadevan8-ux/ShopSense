
from app.graph.workflow import build_persistent_workflow


# Build the persistent workflow
app, connection = build_persistent_workflow()

# Unique workflow thread
config = {
    "configurable": {
        "thread_id": "shopsense-order-test-001"
    }
}

# Test customer query
initial_state = {
    "ticket_id": "ORDER-TEST-001",
    "customer_id": "KW-C-00317",
    "customer_message": (
        "Please check the status of my order KW-O-000000."
    )
}

try:
    print("\nStarting ShopSense order workflow...\n")

    result = app.invoke(initial_state, config=config)

    print("WORKFLOW RESULT")
    print("-------------------------")

    print("Issue type:", result.get("issue_type"))
    print("Assigned agent:", result.get("assigned_agent"))
    print("Action result:", result.get("action_result"))
    print("Approval required:", result.get("requires_human_approval"))
    print("Workflow status:", result.get("workflow_status"))

finally:
    connection.close()
