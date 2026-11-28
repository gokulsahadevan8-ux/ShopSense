import traceback
from uuid import uuid4

from app.graph.workflow import build_persistent_workflow
from app.memory.database import initialize_database
from app.main import prepare_ticket_state


customer_id = "KW-C-00317"
customer_message = (
    "My order KW-O-000000 arrived damaged. Please process a refund."
)
ticket_id = f"debug-{uuid4().hex[:8]}"

connection = None

try:
    initialize_database()
    workflow, connection = build_persistent_workflow()

    state = prepare_ticket_state(
        ticket_id=ticket_id,
        customer_id=customer_id,
        customer_message=customer_message,
        order_id=None,
        working_history=[],
        episodic_events=[],
        semantic_facts=[],
    )

    config = {
        "configurable": {
            "thread_id": ticket_id
        }
    }

    print("Running workflow directly...")
    result = workflow.invoke(state, config=config)

    print("\nWORKFLOW RESULT:")
    print(result)

except Exception:
    print("\nFULL ERROR TRACEBACK:")
    traceback.print_exc()

finally:
    if connection is not None:
        connection.close()