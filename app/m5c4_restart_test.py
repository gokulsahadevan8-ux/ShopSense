import sys
from app.graph.workflow import build_persistent_workflow
from langgraph.types import Command

if len(sys.argv) != 3 or sys.argv[1] not in {"pause", "resume"}:
    raise SystemExit(
        "Usage: python m5c4_restart_test.py pause|resume THREAD_ID"
    )

stage, thread_id = sys.argv[1], sys.argv[2]
workflow, connection = build_persistent_workflow()
config = {
    "configurable": {"thread_id": thread_id},
    "recursion_limit": 25,
}

try:
    if stage == "pause":
        # Seed a checkpoint immediately before the approval node.
        workflow.update_state(
            config,
            {"pending_approvals": [{"request": "M5.C4 restart test"}]},
            as_node="order_action",
        )

        result = workflow.invoke(None, config=config)
        print("Pause result:", result.get("__interrupt__"))
        print("Checkpoint saved. Stop this process, then run the resume command.")

    else:
        result = workflow.invoke(
            Command(resume={"approved": True, "approver": "M5.C4 test"}),
            config=config,
        )
        print("Resume status:", result.get("workflow_status"))
        print("Approval result:", result.get("approval_result"))
        print("Next nodes:", workflow.get_state(config).next)

finally:
    connection.close()