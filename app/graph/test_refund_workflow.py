
import sqlite3

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from app.graph.state import ShopSenseState
from app.graph.nodes import human_approval_node

connection = sqlite3.connect(
    "data/shopsense_workflow.sqlite",
    check_same_thread=False
)

checkpointer = SqliteSaver(connection)
checkpointer.setup()

graph = StateGraph(ShopSenseState)
graph.add_node("human_approval", human_approval_node)
graph.add_edge(START, "human_approval")
graph.add_edge("human_approval", END)

app = graph.compile(checkpointer=checkpointer)

config = {
    "configurable": {
        "thread_id": "shopsense-existing-refund-approval-001"
    }
}

try:
    print("Resuming approval workflow...")

    result = app.invoke(
        Command(
            resume={
                "approved": True,
                "approver": "ops_manager"
            }
        ),
        config=config
    )

    print("\nAPPROVAL RESULT")
    print("Approval status:", result.get("approval_status"))
    print("Approval details:", result.get("approval_result"))
    print("Workflow status:", result.get("workflow_status"))

finally:
    connection.close()
