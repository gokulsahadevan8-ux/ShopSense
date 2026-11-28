
import sys

from .database import get_connection
from .working import save_message
from .episodic import save_event
from .procedural import save_procedure


USER_A = "c5_remaining_user_A"
USER_B = "c5_remaining_user_B"
SESSION_ID = "shared_test_session"


def write_test_data():
    """Save separate memory records for two users."""

    conn = get_connection()
    cursor = conn.cursor()

    # Clean up previous test records
    for user_id in [USER_A, USER_B]:
        cursor.execute(
            "DELETE FROM working_memory WHERE user_id = ?",
            (user_id,)
        )

        cursor.execute(
            "DELETE FROM episodic_memory WHERE user_id = ?",
            (user_id,)
        )

        cursor.execute(
            "DELETE FROM procedural_memory WHERE scope_id = ?",
            (user_id,)
        )

    conn.commit()
    conn.close()

    # 1. Working memory
    save_message(
        USER_A, SESSION_ID, "user", "User A message"
    )

    save_message(
        USER_B, SESSION_ID, "user", "User B message"
    )

    # 2. Episodic memory
    save_event(
        USER_A,
        SESSION_ID,
        "test_event",
        "User A event"
    )

    save_event(
        USER_B,
        SESSION_ID,
        "test_event",
        "User B event"
    )

    # 3. Procedural memory
    save_procedure(
        procedure_name="c5_test_procedure",
        steps=["Step A1", "Step A2"],
        description="Procedure belonging to User A",
        scope_id=USER_A
    )

    save_procedure(
        procedure_name="c5_test_procedure",
        steps=["Step B1", "Step B2"],
        description="Procedure belonging to User B",
        scope_id=USER_B
    )

    print("\nTest data saved successfully!")


def read_test_data():
    """Read and display records separately for each user."""

    conn = get_connection()
    cursor = conn.cursor()

    for user_id in [USER_A, USER_B]:

        print(f"\n--- {user_id} ---")

        # Read working memory
        cursor.execute(
            """
            SELECT session_id, role, content
            FROM working_memory
            WHERE user_id = ?
            """,
            (user_id,)
        )

        working_records = [
            dict(row) for row in cursor.fetchall()
        ]

        print("Working memory:", working_records)

        # Read episodic memory
        cursor.execute(
            """
            SELECT session_id, event_type, event_description
            FROM episodic_memory
            WHERE user_id = ?
            """,
            (user_id,)
        )

        episodic_records = [
            dict(row) for row in cursor.fetchall()
        ]

        print("Episodic memory:", episodic_records)

        # Read procedural memory
        cursor.execute(
            """
            SELECT procedure_name, description, steps_json
            FROM procedural_memory
            WHERE scope_id = ? AND is_active = 1
            """,
            (user_id,)
        )

        procedural_records = [
            dict(row) for row in cursor.fetchall()
        ]

        print("Procedural memory:", procedural_records)

        # Verify that each memory type contains one record
        assert len(working_records) == 1, (
            f"Working memory test failed for {user_id}"
        )

        assert len(episodic_records) == 1, (
            f"Episodic memory test failed for {user_id}"
        )

        assert len(procedural_records) == 1, (
            f"Procedural memory test failed for {user_id}"
        )

    # Verify that User A and User B have different records
    assert working_records[0]["content"] == "User B message"

    conn.close()

    print("\nSUCCESS: All six memory records were retrieved!")
    print("SUCCESS: Both users have separate memory records!")


if __name__ == "__main__":

    if len(sys.argv) > 1 and sys.argv[1] == "write":
        write_test_data()

    elif len(sys.argv) > 1 and sys.argv[1] == "read":
        read_test_data()

    else:
        print("Use the following commands:")
        print("python app\\memory\\test_c5_remaining.py write")
        print("python app\\memory\\test_c5_remaining.py read")
