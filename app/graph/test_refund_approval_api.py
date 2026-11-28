
import csv
import shutil
import tempfile
from pathlib import Path

import app.order_tools as order_tools
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command

from app.graph.nodes import human_approval_node
from app.graph.state import ShopSenseState


REFUND_ID = "KW-RF-00011"
TEST_APPROVER = "finance"


def read_refund(refunds_file, refund_id):
    with open(refunds_file, "r", newline="", encoding="utf-8") as file:
        refunds = list(csv.DictReader(file))

    return next(
        (row for row in refunds if row["refund_id"] == refund_id),
        None
    )


def run_test():
    original_project_root = order_tools.PROJECT_ROOT

    original_refunds_file = (
        original_project_root
        / "data"
        / "shopsense"
        / "mock_api"
        / "refunds.csv"
    )

    original_refund = read_refund(original_refunds_file, REFUND_ID)

    if original_refund is None:
        raise ValueError(f"Refund {REFUND_ID} was not found.")

    print("Original refund status:", original_refund["status"])

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            test_root = Path(temp_dir)

            original_mock_api = (
                original_project_root
                / "data"
                / "shopsense"
                / "mock_api"
            )

            test_mock_api = (
                test_root
                / "data"
                / "shopsense"
                / "mock_api"
            )

            # Copy mock API data into an isolated temporary directory.
            shutil.copytree(original_mock_api, test_mock_api)

            test_refunds_file = test_mock_api / "refunds.csv"

            # Change the test copy from requested to pending.
            with open(
                test_refunds_file,
                "r",
                newline="",
                encoding="utf-8"
            ) as file:
                reader = csv.DictReader(file)
                fieldnames = reader.fieldnames
                refunds = list(reader)

            found = False

            for refund in refunds:
                if refund["refund_id"] == REFUND_ID:
                    refund["status"] = "pending"
                    found = True
                    break

            if not found:
                raise ValueError("Test refund was not found in copied data.")

            with open(
                test_refunds_file,
                "w",
                newline="",
                encoding="utf-8"
            ) as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(refunds)

            # Redirect order tools to the temporary data copy.
            order_tools.PROJECT_ROOT = test_root

            # Build a small workflow containing the real approval node.
            builder = StateGraph(ShopSenseState)
            builder.add_node("human_approval", human_approval_node)
            builder.set_entry_point("human_approval")
            builder.add_edge("human_approval", END)

            workflow = builder.compile(checkpointer=MemorySaver())

            ticket_id = "REFUND-APPROVAL-TEST-001"
            config = {
                "configurable": {
                    "thread_id": ticket_id
                }
            }

            initial_state = {
                "ticket_id": ticket_id,
                "customer_id": "CUST-TEST",
                "customer_message": "Test refund approval",
                "pending_approvals": [
                    {
                        "type": "refund",
                        "request_id": REFUND_ID
                    }
                ],
                "requires_human_approval": True,
                "approval_status": None,
                "workflow_status": "pending_approval"
            }

            print("\nSTEP 1: Starting approval workflow")

            first_result = workflow.invoke(initial_state, config)

            snapshot = workflow.get_state(config)

            if "human_approval" not in snapshot.next:
                raise AssertionError(
                    "Workflow did not pause for human approval."
                )

            print("SUCCESS: Workflow paused for human approval.")

            print("\nSTEP 2: Submitting approval")

            result = workflow.invoke(
                Command(
                    resume={
                        "approved": True,
                        "approver": TEST_APPROVER
                    }
                ),
                config
            )

            print("\nSTEP 3: Checking temporary refund record")

            updated_refund = read_refund(
                test_refunds_file,
                REFUND_ID
            )

            print("Temporary refund status:", updated_refund["status"])
            print("Approved by:", updated_refund["approved_by"])

            if updated_refund["status"] != "approved":
                raise AssertionError("Refund was not approved.")

            if updated_refund["approved_by"] != TEST_APPROVER:
                raise AssertionError("Incorrect approver recorded.")

            print("\nSTEP 4: Checking original data")

            unchanged_refund = read_refund(
                original_refunds_file,
                REFUND_ID
            )

            if unchanged_refund["status"] != original_refund["status"]:
                raise AssertionError(
                    "Original refunds.csv was unexpectedly modified."
                )

            print("SUCCESS: Original refunds.csv remains unchanged.")

            print("\nFinal workflow state:")
            print("Approval status:", result.get("approval_status"))
            print("Workflow status:", result.get("workflow_status"))
            print("Approval result:", result.get("approval_result"))

            print("\nSUCCESS: Refund approval test passed.")

    finally:
        order_tools.PROJECT_ROOT = original_project_root


if __name__ == "__main__":
    run_test()
