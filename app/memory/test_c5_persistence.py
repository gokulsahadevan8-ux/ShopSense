
import sys

from .database import get_connection

USER_A = "c5_test_user_A"
USER_B = "c5_test_user_B"

def write_test_data():
    """Save separate preferences for two customers."""

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Remove previous test records
        cursor.execute(
            """
            DELETE FROM semantic_memory
            WHERE user_id IN (?, ?)
            """,
            (USER_A, USER_B)
        )

        # Save User A preference
        cursor.execute(
            """
            INSERT INTO semantic_memory
            (user_id, fact_key, fact_value, confidence, is_active)
            VALUES (?, ?, ?, ?, ?)
            """,
            (USER_A, "refund_preference", "Original payment", 1.0, 1)
        )

        # Save User B preference
        cursor.execute(
            """
            INSERT INTO semantic_memory
            (user_id, fact_key, fact_value, confidence, is_active)
            VALUES (?, ?, ?, ?, ?)
            """,
            (USER_B, "refund_preference", "Store credit", 1.0, 1)
        )

        conn.commit()

        print("Test data saved successfully!")
        print("User A preference: Original payment")
        print("User B preference: Store credit")

    finally:
        conn.close()

def read_test_data():
    """Retrieve each customer's preferences independently."""

    conn = get_connection()
    cursor = conn.cursor()

    try:
        for user_id in [USER_A, USER_B]:

            cursor.execute(
                """
                SELECT fact_key, fact_value
                FROM semantic_memory
                WHERE user_id = ? AND is_active = 1
                """,
                (user_id,)
            )

            rows = cursor.fetchall()

            for row in rows:
                print(
                    f"{user_id}: "
                    f"{row['fact_key']} = {row['fact_value']}"
                )

    finally:
        conn.close()

if __name__ == "__main__":

    if len(sys.argv) > 1 and sys.argv[1] == "write":
        write_test_data()

    elif len(sys.argv) > 1 and sys.argv[1] == "read":
        read_test_data()

    else:
        print("Usage:")
        print("python -m app.memory.test_c5_persistence write")
        print("python -m app.memory.test_c5_persistence read")