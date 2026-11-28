from app.graph.workflow import build_persistent_workflow


def main():

    workflow, connection = build_persistent_workflow()

    test_input = {
        "ticket_id": "M7-TEST-001",
        "customer_id": "KW-C-00317",
        "customer_message": (
            "The product caused an electric shock. "
            "I am concerned about my safety."
        )
    }

    print("\nTesting ShopSense with Langfuse tracing...\n")

    result = workflow.invoke(
        test_input,
        config={
            "configurable": {
                "thread_id": "m7-langfuse-test-001"
            }
        }
    )

    print("\nWORKFLOW RESULT")
    print("-------------------------")
    print("Issue type:", result.get("issue_type"))
    print("Sentiment:", result.get("sentiment"))
    print("Urgency:", result.get("urgency"))
    print("Assigned agent:", result.get("assigned_agent"))
    print("Escalation result:", result.get("escalation_result"))
    print("Workflow status:", result.get("workflow_status"))

    from app.observability.langfuse_client import flush_langfuse
    flush_langfuse()
    connection.close()


if __name__ == "__main__":
    main()