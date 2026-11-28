
import sqlite3
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from app.graph.state import ShopSenseState
from app.graph.nodes import human_approval_node
from app.main import submit_approval, ApprovalRequest


# --------------------------------------------------
# 1. Create an isolated test database
# --------------------------------------------------

project_root = Path(__file__).resolve().parents[2]

database_path = (
    project_root / "data" / "shopsense_approval_api_test.sqlite"
)

database_path.parent.mkdir(parents=True, exist_ok=True)

connection = sqlite3.connect(
    str(database_path),
    check_same_thread=False
)

checkpointer = SqliteSaver(connection)
checkpointer.setup()


# --------------------------------------------------
# 2. Build a test-only approval workflow
# --------------------------------------------------

graph = StateGraph(ShopSenseState)

graph.add_node("human_approval", human_approval_node)
graph.add_edge(START, "human_approval")
graph.add_edge("human_approval", END)

workflow = graph.compile(checkpointer=checkpointer)


# --------------------------------------------------
# 3. Create a test API using the existing endpoint
# --------------------------------------------------

test_api = FastAPI()

test_api.state.workflow = workflow

test_api.post("/tickets/{ticket_id}/approval")(
    submit_approval
)


# --------------------------------------------------
# 4. Start a dummy approval request
# --------------------------------------------------

ticket_id = "APPROVAL-API-TEST-001"

config = {
    "configurable": {
        "thread_id": ticket_id
    }
}

initial_state = {
    "ticket_id": ticket_id,
    "customer_id": "CUST-TEST",
    "customer_message": "Test approval request",
    "pending_approvals": [
        {
            "type": "test",
            "request_id": "TEST-REQUEST-001"
        }
    ],
    "requires_human_approval": True,
    "workflow_status": "awaiting_approval"
}

try:

    print("\nSTEP 1: Starting dummy approval workflow")

    workflow.invoke(
        initial_state,
        config=config
    )

    snapshot = workflow.get_state(config)

    print("Pending workflow nodes:", snapshot.next)

    if "human_approval" not in snapshot.next:
        raise RuntimeError(
            "Workflow did not pause at human approval."
        )

    print("SUCCESS: Workflow paused for approval.")


    # --------------------------------------------------
    # 5. Test the actual FastAPI approval endpoint
    # --------------------------------------------------

    print("\nSTEP 2: Rejecting through the API")

    with TestClient(test_api) as client:

        response = client.post(
            f"/tickets/{ticket_id}/approval",
            json={
                "approved": False,
                "approver": None
            }
        )

        print("HTTP status:", response.status_code)
        print("Response:", response.json())

        if response.status_code != 200:
            raise RuntimeError("API approval test failed.")

        if response.json().get("approval_status") != "rejected":
            raise RuntimeError("Approval rejection was unsuccessful.")

    print("\nSUCCESS: API approval rejection test passed.")

finally:
    connection.close()
