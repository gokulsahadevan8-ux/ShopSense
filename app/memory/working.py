
from app.memory.database import get_connection
from app.memory.database import initialize_database

# 1. SAVE A MESSAGE
def save_message(user_id, session_id, role, content):

    # Approximate token count: 1 token per 4 characters
    approx_tokens = max(1, len(content) // 4)

    connection = get_connection()

    connection.execute(
        """
        INSERT INTO working_memory
        (user_id, session_id, role, content, approx_tokens)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, session_id, role, content, approx_tokens)
    )

    connection.commit()
    connection.close()

    print("Message saved successfully!")


# 2. RETRIEVE COMPLETE CONVERSATION HISTORY
def get_conversation_history(user_id, session_id):

    connection = get_connection()

    cursor = connection.execute(
        """
        SELECT role, content, approx_tokens, created_at
        FROM working_memory
        WHERE user_id = ? AND session_id = ?
        ORDER BY id ASC
        """,
        (user_id, session_id)
    )

    messages = cursor.fetchall()
    connection.close()

    return [dict(message) for message in messages]


# 3. RETRIEVE RECENT HISTORY WITHIN TOKEN BUDGET
def get_recent_history(user_id, session_id, max_tokens=1000):

    connection = get_connection()

    cursor = connection.execute(
        """
        SELECT role, content, approx_tokens
        FROM working_memory
        WHERE user_id = ? AND session_id = ?
        ORDER BY id DESC
        """,
        (user_id, session_id)
    )

    messages = cursor.fetchall()
    connection.close()

    selected_messages = []
    total_tokens = 0

    for message in messages:

        if total_tokens + message["approx_tokens"] > max_tokens:
            break

        selected_messages.append(dict(message))
        total_tokens += message["approx_tokens"]

    # Restore chronological order
    selected_messages.reverse()

    return selected_messages


# 4. DELETE TEST MESSAGES
def delete_test_messages(user_id, session_id):

    connection = get_connection()

    connection.execute(
        """
        DELETE FROM working_memory
        WHERE user_id = ? AND session_id = ?
        """,
        (user_id, session_id)
    )

    connection.commit()
    connection.close()

    print("Test messages deleted!")


# 5. TEST THE WORKING MEMORY
if __name__ == "__main__":

    # Clean previous test data
    delete_test_messages("rahul", "session_001")

    # Save three test messages
    save_message(
        "rahul", "session_001",
        "user",
        "My order ORD1025 has not arrived."
    )

    save_message(
        "rahul", "session_001",
        "assistant",
        "Let me check your order."
    )

    save_message(
        "rahul", "session_001",
        "user",
        "Please tell me when my order will arrive."
    )

    # Retrieve complete history
    print("\nCOMPLETE CONVERSATION:")

    history = get_conversation_history("rahul", "session_001")

    for message in history:
        print(message["role"], ":", message["content"])

    # Retrieve history within token budget
    print("\nHISTORY WITHIN TOKEN BUDGET:")

    recent_history = get_recent_history(
        "rahul",
        "session_001",
        max_tokens=15
    )

    total_tokens = sum(
        message["approx_tokens"] for message in recent_history
    )

    for message in recent_history:
        print(message["role"], ":", message["content"])

    print("\nTotal approximate tokens:", total_tokens)
