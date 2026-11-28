from typing import Any, Dict, Optional

from langfuse import observe

from app.order_agent import run_agent


@observe(name="order_actions_agent", as_type="agent")
def run_order_actions_agent(
    customer_message: str,
    customer_id: Optional[str] = None,
    order_details: Optional[Dict[str, Any]] = None,
    policy_answer: Optional[str] = None,
    assigned_agent: Optional[str] = None,
    return_details: bool = True,
) -> Dict[str, Any]:
    """
    Run the underlying Order Agent and return a consistent wrapper response.

    The wrapper uses `customer_id`; the underlying agent expects
    `customer_ref`.
    """

    result = run_agent(
        customer_message=customer_message,
        customer_ref=customer_id,
        return_details=return_details,
        order_details=order_details,
        policy_answer=policy_answer,
        assigned_agent=assigned_agent,
    )

    # Normalize the underlying agent's result into a dictionary.
    if isinstance(result, dict):
        agent_result = result
    else:
        agent_result = {
            "response": str(result) if result is not None else "",
            "pending_approvals": [],
        }

    # Ensure pending_approvals is always a list.
    pending_approvals = agent_result.get("pending_approvals")

    if not isinstance(pending_approvals, list):
        pending_approvals = []

    return {
        "agent": "order_agent",
        "customer_id": customer_id,
        "response": agent_result.get("response", ""),
        "pending_approvals": pending_approvals,
        "requires_approval": bool(pending_approvals),
    }