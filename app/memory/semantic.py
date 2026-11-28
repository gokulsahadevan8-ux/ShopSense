
try:
    from .database import get_connection
except ImportError:
    from database import get_connection

# 1. SAVE OR UPDATE A CUSTOMER FACT
def save_fact(user_id, fact_key, fact_value, confidence=1.0, source_session_id=None):

    connection = get_connection()

    # Check whether this fact already exists
    cursor = connection.execute(
        """
        SELECT id
        FROM semantic_memory
        WHERE user_id = ? AND fact_key = ? AND is_active = 1
        """,
        (user_id, fact_key)
    )

    existing_fact = cursor.fetchone()

    if existing_fact:

        # Update the existing fact
        connection.execute(
            """
            UPDATE semantic_memory
            SET fact_value = ?,
                confidence = ?,
                source_session_id = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (fact_value, confidence, source_session_id, existing_fact["id"])
        )

        print("Existing customer fact updated!")

    else:

        # Insert a new fact
        connection.execute(
            """
            INSERT INTO semantic_memory
            (user_id, fact_key, fact_value, confidence, source_session_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, fact_key, fact_value, confidence, source_session_id)
        )

        print("New customer fact saved!")

    connection.commit()
    connection.close()


# 2. RETRIEVE ALL CUSTOMER FACTS
def get_customer_facts(user_id):

    connection = get_connection()

    cursor = connection.execute(
        """
        SELECT fact_key, fact_value, confidence, updated_at
        FROM semantic_memory
        WHERE user_id = ? AND is_active = 1
        ORDER BY updated_at DESC
        """,
        (user_id,)
    )

    facts = cursor.fetchall()
    connection.close()

    return [dict(fact) for fact in facts]


# 3. DELETE ALL FACTS FOR A TEST CUSTOMER
def delete_test_facts(user_id):

    connection = get_connection()

    connection.execute(
        """
        DELETE FROM semantic_memory
        WHERE user_id = ?
        """,
        (user_id,)
    )

    connection.commit()
    connection.close()

    print("Test customer facts deleted!")


# 4. TEST SEMANTIC MEMORY
if __name__ == "__main__":

    test_user = "semantic_test_user"

    # Clean previous test data
    delete_test_facts(test_user)

    # Store customer preferences
    save_fact(
        test_user,
        "preferred_refund_method",
        "Original payment method",
        source_session_id="session_001"
    )

    save_fact(
        test_user,
        "preferred_contact_method",
        "Email",
        source_session_id="session_001"
    )

    # Customer changes their preference in a later session
    print("\nCUSTOMER CHANGES PREFERENCE:")

    save_fact(
        test_user,
        "preferred_refund_method",
        "Store credit",
        source_session_id="session_002"
    )

    # Retrieve customer facts
    print("\nRETRIEVED CUSTOMER FACTS:")

    facts = get_customer_facts(test_user)

    for fact in facts:
        print(fact["fact_key"], ":", fact["fact_value"])
        print("Confidence:", fact["confidence"])
