from typing import Dict, Any

from app.Triage import classify_ticket


def run_triage_agent(customer_message: str) -> Dict[str, Any]:
    """
    Classifies a customer support ticket and recommends
    which specialised ShopSense agent should handle it.
    """

    ticket = classify_ticket(customer_message)

    issue_type = ticket.issue_type
    sentiment = ticket.sentiment
    urgency = ticket.urgency

    # Determine which agent should handle the ticket
    if urgency == "high" or sentiment == "angry":
        assigned_agent = "escalation_agent"

    elif issue_type == "product_query":
        assigned_agent = "policy_agent"

    elif issue_type in [
        "refund",
        "order_status",
        "delivery_delay",
        "cancellation",
        "return",
        "damaged_item",
        "payment_issue",
    ]:
        assigned_agent = "order_agent"

    elif issue_type == "miscellaneous":
        assigned_agent = "escalation_agent"

    else:
        # Unknown or unsupported issue types go to escalation
        assigned_agent = "escalation_agent"

    return {
        "issue_type": issue_type,
        "order_id": ticket.order_id,
        "sentiment": sentiment,
        "product_category": ticket.product_category,
        "urgency": urgency,
        "assigned_agent": assigned_agent,
    }


if __name__ == "__main__":
    message = (
        "My order KW-O-000000 has not arrived. "
        "Please tell me where it is."
    )

    result = run_triage_agent(message)

    print("\nTICKET TRIAGE AGENT RESULT")
    print(result)