import json

try:
    from .database import get_connection
except ImportError:
    from database import get_connection


# ==================================================
# 1. SAVE A NEW PROCEDURE VERSION
# ==================================================

def save_procedure(
    procedure_name,
    steps,
    description="",
    scope_id="shopsense",
):
    connection = get_connection()

    try:
        # Find the latest version of this procedure.
        cursor = connection.execute(
            """
            SELECT MAX(version)
            FROM procedural_memory
            WHERE scope_id = ? AND procedure_name = ?
            """,
            (scope_id, procedure_name),
        )

        latest_version = cursor.fetchone()[0]
        new_version = (latest_version or 0) + 1

        # Deactivate the previous active version.
        connection.execute(
            """
            UPDATE procedural_memory
            SET is_active = 0,
                updated_at = CURRENT_TIMESTAMP
            WHERE scope_id = ?
              AND procedure_name = ?
              AND is_active = 1
            """,
            (scope_id, procedure_name),
        )

        # Insert the new active version.
        connection.execute(
            """
            INSERT INTO procedural_memory
            (
                scope_id,
                procedure_name,
                version,
                description,
                steps_json,
                is_active
            )
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (
                scope_id,
                procedure_name,
                new_version,
                description,
                json.dumps(steps),
            ),
        )

        connection.commit()

    finally:
        connection.close()

    print(f"Procedure saved successfully! Version: {new_version}")
    return new_version


# ==================================================
# 2. RETRIEVE THE ACTIVE PROCEDURE
# ==================================================

def get_procedure(procedure_name, scope_id="shopsense"):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            SELECT
                procedure_name,
                version,
                description,
                steps_json
            FROM procedural_memory
            WHERE scope_id = ?
              AND procedure_name = ?
              AND is_active = 1
            """,
            (scope_id, procedure_name),
        )

        procedure = cursor.fetchone()

    finally:
        connection.close()

    if procedure is None:
        return None

    result = dict(procedure)
    result["steps"] = json.loads(result.pop("steps_json"))

    return result


# ==================================================
# 3. RETRIEVE ALL VERSIONS
# ==================================================

def get_procedure_history(procedure_name, scope_id="shopsense"):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            SELECT
                procedure_name,
                version,
                description,
                is_active
            FROM procedural_memory
            WHERE scope_id = ?
              AND procedure_name = ?
            ORDER BY version DESC
            """,
            (scope_id, procedure_name),
        )

        versions = cursor.fetchall()

    finally:
        connection.close()

    return [dict(version) for version in versions]


# ==================================================
# 4. DELETE TEST PROCEDURES
# ==================================================

def delete_test_procedures(procedure_name, scope_id="shopsense"):
    connection = get_connection()

    try:
        connection.execute(
            """
            DELETE FROM procedural_memory
            WHERE scope_id = ? AND procedure_name = ?
            """,
            (scope_id, procedure_name),
        )

        connection.commit()

    finally:
        connection.close()

    print("Test procedures deleted!")


# ==================================================
# 5. TEST PROCEDURAL MEMORY
# ==================================================

if __name__ == "__main__":
    test_procedure = "handle_refund_test"

    # Remove only this test procedure from earlier test runs.
    delete_test_procedures(test_procedure)

    # --------------------------------------------------
    # SAVE VERSION 1
    # --------------------------------------------------

    print("\nSAVING VERSION 1")

    version_1_steps = [
        "Retrieve the customer order",
        "Check refund eligibility",
        "Calculate the refund amount",
        "Initiate the refund",
        "Inform the customer",
    ]

    save_procedure(
        procedure_name=test_procedure,
        description="Original refund handling procedure",
        steps=version_1_steps,
    )

    # Confirm Version 1 can be retrieved.
    version_1 = get_procedure(test_procedure)

    assert version_1 is not None, "Version 1 was not retrieved!"
    assert version_1["version"] == 1, "Expected Version 1 to be active!"
    assert version_1["steps"] == version_1_steps, (
        "Retrieved Version 1 steps do not match!"
    )

    print("PASS: Version 1 saved and retrieved.")

    # --------------------------------------------------
    # SAVE VERSION 2
    # --------------------------------------------------

    print("\nSAVING VERSION 2")

    version_2_steps = [
        "Retrieve the customer order",
        "Check refund eligibility",
        "Check whether a refund was already initiated",
        "Calculate the refund amount",
        "Initiate the refund",
        "Inform the customer",
    ]

    save_procedure(
        procedure_name=test_procedure,
        description="Updated refund handling procedure",
        steps=version_2_steps,
    )

    # --------------------------------------------------
    # VERIFY ACTIVE VERSION
    # --------------------------------------------------

    print("\nVERIFYING ACTIVE PROCEDURE")

    active_procedure = get_procedure(test_procedure)

    assert active_procedure is not None, "No active procedure was retrieved!"
    assert active_procedure["version"] == 2, (
        "Version 2 should be the active version!"
    )
    assert active_procedure["steps"] == version_2_steps, (
        "Active procedure steps do not match Version 2!"
    )

    print("Active procedure:", active_procedure["procedure_name"])
    print("Version:", active_procedure["version"])
    print("Description:", active_procedure["description"])

    for number, step in enumerate(active_procedure["steps"], start=1):
        print(f"{number}. {step}")

    # --------------------------------------------------
    # VERIFY VERSION HISTORY
    # --------------------------------------------------

    print("\nVERIFYING PROCEDURE VERSION HISTORY")

    history = get_procedure_history(test_procedure)

    for version in history:
        print(
            "Version:", version["version"],
            "| Active:", version["is_active"],
            "| Description:", version["description"],
        )

    version_status = {
        version["version"]: version["is_active"]
        for version in history
    }

    assert version_status.get(2) == 1, (
        "Version 2 should be active!"
    )
    assert version_status.get(1) == 0, (
        "Version 1 should be inactive!"
    )

    print("\nPASS: Procedural memory save, retrieval, update, and history test.")