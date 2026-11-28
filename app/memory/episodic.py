import json

from app.memory.database import get_connection


# ==================================================
# 1. SAVE AN EVENT
# ==================================================

def save_event(
    user_id,
    session_id,
    event_type,
    event_description,
    metadata=None,
):
    if metadata is None:
        metadata = {}

    metadata_json = json.dumps(metadata)

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO episodic_memory
            (
                user_id,
                session_id,
                event_type,
                event_description,
                metadata_json
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_id,
                session_id,
                event_type,
                event_description,
                metadata_json,
            ),
        )

        connection.commit()

    finally:
        connection.close()

    print("Event saved successfully!")


# ==================================================
# 2. RETRIEVE EVENTS FOR A CUSTOMER
# ==================================================

def get_recent_events(user_id, limit=10):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            SELECT
                session_id,
                event_type,
                event_description,
                metadata_json,
                created_at
            FROM episodic_memory
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        )

        events = cursor.fetchall()

    finally:
        connection.close()

    result = []

    for event in events:
        event_dict = dict(event)

        event_dict["metadata"] = json.loads(
            event_dict.pop("metadata_json")
        )

        result.append(event_dict)

    return result


# ==================================================
# 3. DELETE TEST EVENTS
# ==================================================

def delete_test_events(user_id):
    connection = get_connection()

    try:
        connection.execute(
            """
            DELETE FROM episodic_memory
            WHERE user_id = ?
            """,
            (user_id,),
        )

        connection.commit()

    finally:
        connection.close()

    print("Test events deleted!")


# ==================================================
# 4. TEST EPISODIC MEMORY
# ==================================================

if __name__ == "__main__":
    test_user = "episodic_cross_session_test"

    # Remove events from previous test runs.
    delete_test_events(test_user)

    # --------------------------------------------------
    # SESSION 1: SAVE AN EVENT
    # --------------------------------------------------

    session_1 = "session_001"

    print(f"\nSAVING EVENT IN {session_1}")

    save_event(
        user_id=test_user,
        session_id=session_1,
        event_type="refund_request",
        event_description=(
            "Customer requested a refund for order ORD1025."
        ),
        metadata={
            "order_id": "ORD1025",
            "refund_amount": 850,
        },
    )

    # --------------------------------------------------
    # SESSION 2: RETRIEVE THE SAME CUSTOMER'S HISTORY
    # --------------------------------------------------

    session_2 = "session_002"

    print(f"\nRETRIEVING CUSTOMER HISTORY IN {session_2}")

    # Retrieval is by user_id, so events from earlier
    # sessions should be available to the same customer.
    events = get_recent_events(test_user)

    for event in events:
        print("\nEvent type:", event["event_type"])
        print("Description:", event["event_description"])
        print("Original session:", event["session_id"])
        print("Created at:", event["created_at"])
        print("Metadata:", event["metadata"])

    # --------------------------------------------------
    # VERIFY THE SESSION 1 EVENT WAS RETRIEVED
    # --------------------------------------------------

    session_1_event_retrieved = any(
        event.get("session_id") == session_1
        and event.get("event_type") == "refund_request"
        and event.get("event_description")
        == "Customer requested a refund for order ORD1025."
        for event in events
    )

    assert session_1_event_retrieved, (
        "Cross-session retrieval failed: "
        "the event from session_001 was not retrieved."
    )

    print("\nCROSS-SESSION STORAGE/RETRIEVAL TEST PASSED")