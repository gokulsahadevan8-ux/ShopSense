
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.graph.state import ShopSenseState
from app.graph.nodes import human_approval_node


def main():

    # Create a small test workflow around the approval node
    graph = StateGraph(ShopSenseState)

    graph.add_node("approval", human_approval_node)
    graph.add_edge(START, "approval")
    graph.add_edge("approval", END)

    workflow = graph.compile(
        checkpointer=InMemorySaver()
    )

    config = {
        "configurable": {
            "thread_id": "m6-approval-test-001"
        }
    }

    # Synthetic request: no real refund record is created
    test_input = {
        "pending_approvals": [
            {
                "type": "refund",
                "request_id": "FAKE-REFUND-TEST-001",
                "order_ref": "KW-O-000000",
                "amount_inr": 1500,
                "required_approver": "team_lead"
            }
        ]
    }

    print("\nTEST 1: Requesting human approval")

    result = workflow.invoke(test_input, config)

    print("Approval interrupt:", result.get("__interrupt__"))

    print("\nTEST 2: Rejecting the synthetic request")

    result = workflow.invoke(
        Command(
            resume={
                "approved": False,
                "approver": "team_lead"
            }
        ),
        config
    )

    print("Approval status:", result.get("approval_status"))
    print("Workflow status:", result.get("workflow_status"))
    print("Approval result:", result.get("approval_result"))


if __name__ == "__main__":
    main()
