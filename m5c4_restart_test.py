import sys

from langgraph.types import Command
from app.graph.workflow import build_persistent_workflow


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in {"pause", "resume"}:
        print("Usage:")
        print("  python m5c4_restart_test.py pause <thread_id>")
        print("  python m5c4_restart_test.py resume <thread_id>")
        raise SystemExit(1)

    mode = sys.argv[1]
    thread_id = sys.argv[2]

    workflow, connection = build_persistent_workflow()

    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 25,
    }

    try:
        if mode == "pause":
            # Seed a state that should route to human approval.
            workflow.update_state(
                config,
                {
                    "customer_message": (
                        "The item arrived damaged and needs human review."
                    ),
                    "requires_human_approval": True,
                    "pending_approvals": [
                        {"request": "M5.C4 restart test"}
                    ],
                },
                as_node="order_action",
            )

            print(f"Starting pause test for thread: {thread_id}")
            result = workflow.invoke(None, config)
            print("Workflow returned without pausing:")
            print(result)

        else:
            print(f"Resuming thread: {thread_id}")
            result = workflow.invoke(
                Command(
                    resume={
                        "approved": True,
                        "approver": "M5.C4 test",
                    }
                ),
                config,
            )
            print("Resume result:")
            print(result)

    finally:
        connection.close()


if __name__ == "__main__":
    main()