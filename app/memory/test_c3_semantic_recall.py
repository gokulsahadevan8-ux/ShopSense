from app.memory.semantic import save_fact, get_customer_facts

USER_ID = "KW-C-00192"


def save_customer_preference():
    save_fact(
        user_id=USER_ID,
        fact_key="preferred_refund_method",
        fact_value="UPI",
        confidence=0.95,
        source_session_id="M3C3-SESSION-1",
    )
    print("Saved UPI preference in session M3C3-SESSION-1.")


def recall_customer_preference():
    facts = get_customer_facts(user_id=USER_ID)
    print("Retrieved facts:", facts)

    assert any(
        fact["fact_key"] == "preferred_refund_method"
        and fact["fact_value"] == "UPI"
        for fact in facts
    ), "UPI preference was not recalled!"

    print("PASS: UPI preference recalled for KW-C-00192.")


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2 or sys.argv[1] not in {"write", "read"}:
        print("Usage: python -m app.memory.test_c3_semantic_recall write|read")
    elif sys.argv[1] == "write":
        save_customer_preference()
    else:
        recall_customer_preference()