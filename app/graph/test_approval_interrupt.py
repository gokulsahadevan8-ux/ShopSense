
import sqlite3

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from app.graph.state import ShopSenseState
from app.graph.nodes import human_approval_node


# Create a separate test checkpoint database
connection = sqlite3.connect(
    "data/shopsense_approval_test.sqlite",
    check_same_thread=False
)

checkpointer = SqliteSaver(connection)
checkpointer.setup()


# Build a small graph containing only the approval node
graph = StateGraph(ShopSenseState)

graph.add_node("approval", human_approval_node)
graph.add_edge(START, "approval")
graph.add_edge("approval", END)

app = graph.compile(checkpointer=checkpointer)


# Every workflow needs a unique thread ID
config = {
    "configurable": {
        "thread_id": "approval-test-001"
    }
}


# Create a dummy request; no real refund or replacement
initial_state = {
    "customer_id": "CUST-TEST",
    "customer_message": "Test approval workflow",
    "pending_approvals": [
        {
            "type": "test",
            "request_id": "TEST-001",
            "order_ref": "TEST-ORDER"
        }
    ],
    "requires_human_approval": True
}


# Start the workflow
print("\nSTEP 1: Starting approval workflow")

result = app.invoke(initial_state, config=config)

print("Workflow paused:", bool(result.get("__interrupt__")))

if not result.get("__interrupt__"):
    raise RuntimeError("Expected workflow to pause for approval.")


# Resume with a human rejection
print("\nSTEP 2: Resuming with human rejection")

result = app.invoke(
    Command(
        resume={
            "approved": False,
            "approver": None
        }
    ),
    config=config
)

print("Approval status:", result.get("approval_status"))
print("Workflow status:", result.get("workflow_status"))
print("Approval result:", result.get("approval_result"))


if result.get("approval_status") != "rejected":
    raise RuntimeError("Approval rejection test failed.")

print("\nSUCCESS: Human approval interrupt and resume work.")

connection.close()
