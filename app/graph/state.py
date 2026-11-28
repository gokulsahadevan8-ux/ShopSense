import operator
from typing import Annotated, TypedDict, Optional, List, Dict, Any


def overwrite(current_value: Any, new_value: Any) -> Any:
    """Use the latest value for router/control fields."""
    return new_value


class ShopSenseState(TypedDict, total=False):

    # Ticket information
    ticket_id: str
    customer_id: str
    customer_message: str
    order_id: Optional[str]
    control_hops: int
    review_revisions: int
    review_decision: str
    review_feedback: str

    # Working memory
    session_id: str
    working_history: List[Dict[str, Any]]

    # Triage results
    issue_type: str
    sentiment: str
    urgency: str
    assigned_agent: Annotated[str, overwrite]
    product_category: Optional[str]

    # Policy RAG results
    policy_answer: str
    policy_citations: List[str]
    policy_abstained: bool

    # Order lookup results
    order_details: Dict[str, Any]
    order_lookup_status: str

    # Order action results
    action_result: Dict[str, Any]

    # Human approval information
    pending_approvals: List[Dict[str, Any]]
    approval_status: str
    approval_decision: Dict[str, Any]
    approval_result: Dict[str, Any]

    # Escalation information
    escalation_reason: str
    escalation_result: Dict[str, Any]

    # Workflow information
    requires_human_approval: Annotated[bool, overwrite]

    # M8C3: guardrail scan and enforcement
    guardrail_status: str
    guardrail_stage: str
    guardrail_reason: str
    guardrail_findings: List[Dict[str, Any]]

    final_response: str
    workflow_status: str

    # Retrieved long-term memory
    episodic_events: List[Dict[str, Any]]
    semantic_facts: List[Dict[str, Any]]

    # Audit trail: append new entries from graph nodes
    audit_trail: Annotated[List[Dict[str, Any]], operator.add]