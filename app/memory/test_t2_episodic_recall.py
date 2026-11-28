
import sys

from episodic import save_event, get_recent_events, delete_test_events


USER_ID = "t2_episodic_test_customer"

OLD_SESSION = "session_001"
NEW_SESSION = "session_002"


def write_test_data():
    """Save an event from the customer's first session."""

    # Clean up previous test data for this test customer
    delete_test_events(USER_ID)

    # Customer shares an important piece of information
    save_event(
        user_id=USER_ID,
        session_id=OLD_SESSION,
        event_type="customer_preference",
        event_description=(
            "Customer previously reported receiving a damaged shirt "
            "and requested a replacement."
        ),
        metadata={
            "product": "shirt",
            "issue": "damaged",
            "requested_action": "replacement"
        }
    )

    print("\nPrevious session event saved successfully!")
    print("Session:", OLD_SESSION)


def read_test_data():
    """Retrieve the customer's previous events in a new session."""

    print("\nNEW CUSTOMER SESSION:", NEW_SESSION)

    events = get_recent_events(USER_ID, limit=10)

    print("\nRetrieved episodic memories:")

    for event in events:
        print(event)

    # Verify that the previous interaction was recalled
    matching_events = [
        event for event in events
        if "damaged shirt" in event["event_description"].lower()
    ]

    assert matching_events, (
        "FAILURE: Previous customer interaction was not recalled."
    )

    print("\nSUCCESS: Previous session interaction recalled!")
    print("SUCCESS: Episodic memory is accessible in a new session!")


if __name__ == "__main__":

    if len(sys.argv) > 1 and sys.argv[1] == "write":
        write_test_data()

    elif len(sys.argv) > 1 and sys.argv[1] == "read":
        read_test_data()

    else:
        print("Use these commands:")
        print("python app\\memory\\test_t2_episodic_recall.py write")
        print("python app\\memory\\test_t2_episodic_recall.py read")
