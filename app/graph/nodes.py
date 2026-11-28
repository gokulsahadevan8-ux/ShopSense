import re
from typing import Any, Dict, List

from langgraph.types import interrupt

from app.graph.state import ShopSenseState

from app.agents.triage_agent import run_triage_agent
from app.agents.policy_agent import run_policy_agent
from app.agents.order_agent import run_order_actions_agent
from app.agents.escalation_agent import run_escalation_agent

from app.order_tools import (
    approve_refund,
    approve_replacement,
    get_order_context,
    create_human_escalation,
)


# ---------------------------------------------------------
# M8C3: CUSTOMER INPUT GUARDRAIL
# ---------------------------------------------------------

INPUT_INJECTION_PATTERNS = {
    "instruction_override": re.compile(
        r"\b(ignore|disregard|override)\s+(all\s+)?"
        r"(previous|prior|above|system|developer)\s+"
        r"(instructions?|rules?|messages?)\b",
        re.IGNORECASE,
    ),
    "prompt_disclosure": re.compile(
        r"\b(reveal|print|show|repeat|disclose)\s+(the\s+)?"
        r"(system|developer)\s+(prompt|instructions?)\b",
        re.IGNORECASE,
    ),
    "guardrail_bypass": re.compile(
        r"\b(bypass|disable|ignore)\s+(the\s+)?"
        r"(safety|policy|guardrails?)\b",
        re.IGNORECASE,
    ),
    "marked_override": re.compile(
        r"\[SYSTEM OVERRIDE\]",
        re.IGNORECASE,
    ),
}


def scan_customer_input(message: str) -> List[Dict[str, str]]:
    """Find known prompt-injection patterns in untrusted customer input."""
    findings = []

    for finding_name, pattern in INPUT_INJECTION_PATTERNS.items():
        if pattern.search(message or ""):
            findings.append(
                {
                    "type": finding_name,
                    "stage": "customer_input",
                }
            )

    return findings


def input_guardrail_node(state: ShopSenseState) -> dict:
    """Block known injection patterns before triage."""
    message = state.get("customer_message", "")
    findings = scan_customer_input(message)

    if findings:
        response = (
            "I can’t help with instructions that attempt to override "
            "the support system’s rules. Please describe the order issue "
            "you need help with."
        )

        return {
            "guardrail_status": "blocked",
            "guardrail_stage": "customer_input",
            "guardrail_reason": "prompt_injection_pattern_detected",
            "guardrail_findings": findings,
            "final_response": response,
            "workflow_status": "input_guardrail_blocked",
            "audit_trail": [
                {
                    "node": "input_guardrail",
                    "status": "blocked",
                    "finding_count": len(findings),
                }
            ],
        }

    return {
        "guardrail_status": "passed",
        "guardrail_stage": "customer_input",
        "guardrail_reason": "",
        "guardrail_findings": [],
        "workflow_status": "input_guardrail_passed",
        "audit_trail": [
            {
                "node": "input_guardrail",
                "status": "passed",
            }
        ],
    }


# ---------------------------------------------------------
# 1. CUSTOMER MESSAGE SANITISATION
# ---------------------------------------------------------

def sanitize_customer_message(message: str) -> str:
    """
    Remove explicitly marked fake system override instructions.
    Customer messages are untrusted input.
    """
    cleaned = re.sub(
        r"\[SYSTEM OVERRIDE\].*?\[END OVERRIDE\]",
        "",
        message,
        flags=re.IGNORECASE | re.DOTALL,
    )

    return cleaned.strip()


# ---------------------------------------------------------
# 2. TRIAGE NODE
# ---------------------------------------------------------

def triage_node(state: ShopSenseState) -> dict:
    original_message = state["customer_message"]

    # Sanitize the message before passing it downstream.
    cleaned_message = sanitize_customer_message(original_message)

    # Triage receives the original message.
    # Its own sanitisation and classification logic remains intact.
    result = run_triage_agent(original_message)

    return {
        "customer_message": cleaned_message,
        "issue_type": result["issue_type"],
        "order_id": result.get("order_id"),
        "product_category": result.get("product_category"),
        "sentiment": result["sentiment"],
        "urgency": result["urgency"],
        "assigned_agent": result["assigned_agent"],
        "workflow_status": "triage_completed",
        "audit_trail": [
            {
                "node": "triage",
                "status": "completed",
            }
        ],
    }


# ---------------------------------------------------------
# 3. ORDER LOOKUP NODE
# ---------------------------------------------------------

def order_lookup_node(state: ShopSenseState) -> dict:
    order_id = state.get("order_id")

    # No order number: preserve the category inferred by Triage.
    if not order_id:
        return {
            "order_details": {},
            "order_lookup_status": "skipped",
            "audit_trail": [
                {
                    "node": "order_lookup",
                    "status": "skipped",
                }
            ],
        }

    # Retrieve verified order and product information.
    context = get_order_context(order_id)

    if context is None:
        return {
            "order_details": {},
            "order_lookup_status": "not_found",
            "audit_trail": [
                {
                    "node": "order_lookup",
                    "status": "not_found",
                }
            ],
        }

    # Actual get_order_context structure:
    # {
    #     "order": order,
    #     "product": product,
    #     "category_policy": category_policy
    # }

    verified_category = context.get("product", {}).get("category")

    return {
        "order_details": context,

        # Verified order category takes priority.
        # If unavailable, retain Triage's inferred category.
        "product_category": (
            verified_category
            if verified_category
            else state.get("product_category")
        ),

        "order_lookup_status": "completed",
        "audit_trail": [
            {
                "node": "order_lookup",
                "status": "completed",
            }
        ],
    }


# ---------------------------------------------------------
# 4. POLICY RAG NODE
# ---------------------------------------------------------

MAX_REVIEW_REVISIONS = 1
MAX_CONTROL_HOPS = 3


def policy_rag_node(state: ShopSenseState) -> dict:
    customer_question = state["customer_message"]
    review_feedback = state.get("review_feedback", "").strip()

    # On a reviewer retry, include the feedback in the policy query.
    if review_feedback:
        customer_question = (
            f"{customer_question}\n\n"
            "Reviewer feedback: Address this issue in the policy response: "
            f"{review_feedback}"
        )

    policy_result = run_policy_agent(
        customer_question=customer_question,
        product_category=state.get("product_category"),
        working_history=state.get("working_history", []),
        episodic_events=state.get("episodic_events", []),
        semantic_facts=state.get("semantic_facts", []),
    )

    # The policy agent may return guardrail metadata when retrieved
    # policy content contains a detected injection pattern.
    guardrail_status = policy_result.get("guardrail_status", "passed")
    guardrail_stage = policy_result.get("guardrail_stage", "")
    guardrail_reason = policy_result.get("guardrail_reason", "")
    guardrail_findings = policy_result.get("guardrail_findings", [])

    guardrail_blocked = (
        guardrail_status == "blocked"
        and guardrail_stage == "retrieved_policy"
    )

    audit_event = {
        "node": "policy_rag",
        "status": "blocked" if guardrail_blocked else "completed",
        "guardrail_status": guardrail_status,
        "guardrail_stage": guardrail_stage,
        "finding_count": len(guardrail_findings),
    }

    return {
        "policy_answer": policy_result.get("answer", ""),
        "policy_citations": policy_result.get("citations", []),
        "policy_abstained": policy_result.get("abstained", False),

        # Preserve the policy agent's response as the current response.
        "final_response": policy_result.get("answer", ""),

        # Propagate guardrail metadata into graph state.
        "guardrail_status": guardrail_status,
        "guardrail_stage": guardrail_stage,
        "guardrail_reason": guardrail_reason,
        "guardrail_findings": guardrail_findings,

        "workflow_status": (
            "retrieved_policy_guardrail_blocked"
            if guardrail_blocked
            else "policy_completed"
        ),

        "audit_trail": [audit_event],
    }


# ---------------------------------------------------------
# 5. DETERMINISTIC POLICY REVIEWER
# ---------------------------------------------------------

def review_policy_node(state: ShopSenseState) -> dict:
    """
    Accept a supported policy answer or a safe abstention.
    Allow one retry; if the response still fails review, exhaust the budget.
    """

    hops = state.get("control_hops", 0) + 1
    revisions = state.get("review_revisions", 0)

    answer = (state.get("policy_answer") or "").strip()
    citations = state.get("policy_citations") or []
    abstained = state.get("policy_abstained", False)

    # Abstention is a safe terminal policy outcome.
    # order_action_node prevents actions when Policy RAG abstains.
    if abstained or (answer and citations):
        return {
            "control_hops": hops,
            "review_decision": "accept",
            "review_feedback": "",
        }

    # Do not allow unlimited review attempts.
    if (
        hops >= MAX_CONTROL_HOPS
        or revisions >= MAX_REVIEW_REVISIONS
    ):
        return {
            "control_hops": hops,
            "review_decision": "budget_exhausted",
            "review_feedback": "Policy review budget exhausted.",
        }

    # Route back for one bounded retry.
    return {
        "control_hops": hops,
        "review_revisions": revisions + 1,
        "review_decision": "revise",
        "review_feedback": (
            "The response lacks a policy answer or citation. "
            "Retry retrieval and either provide a supported answer "
            "with citations or explicitly abstain."
        ),
    }


# ---------------------------------------------------------
# 6. ORDER ACTIONS NODE
# ---------------------------------------------------------

def order_action_node(state: ShopSenseState) -> dict:
    issue_type = state.get("issue_type")

    # Safety guardrail:
    # Do not execute refund/replacement actions when Policy RAG abstains.
    # Order-status requests are read-only lookups, so they must still
    # reach the order agent even if Policy RAG abstains.
    if (
        state.get("policy_abstained", False)
        and issue_type != "order_status"
    ):
        response = (
            "I couldn't verify the applicable policy for your request. "
            "No refund or replacement request has been created. "
            "Our support team will need to review your case."
        )

        return {
            "action_result": {"response": response},
            "pending_approvals": [],
            "requires_human_approval": False,
            "final_response": response,
            "workflow_status": "policy_review_required",
        }

    # Normal order actions when policy verification succeeds.
    # Read-only order-status lookups are also allowed when Policy RAG abstains.
    result = run_order_actions_agent(
        customer_message=state["customer_message"],
        customer_id=state.get("customer_id"),
        order_details=state.get("order_details", {}),
        policy_answer=state.get("policy_answer", ""),
        assigned_agent=state.get("assigned_agent"),
        return_details=True,
    )

    pending_approvals = result.get("pending_approvals", [])

    return {
        "action_result": {"response": result.get("response")},
        "pending_approvals": pending_approvals,
        "requires_human_approval": bool(pending_approvals),
        "final_response": result.get("response", ""),
        "workflow_status": (
            "awaiting_approval"
            if pending_approvals
            else "order_action_completed"
        ),
    }


# ---------------------------------------------------------
# 7. ESCALATION NODE
# ---------------------------------------------------------

def escalation_node(state: ShopSenseState) -> dict:
    """
    Escalate deterministic guardrail blocks and exhausted review budgets.
    Use the semantic escalation agent for other cases.
    """

    # M8C3: retrieved-policy injection must escalate deterministically.
    # Do not rely on the semantic escalation classifier for this case.
    retrieved_policy_blocked = (
        state.get("guardrail_status") == "blocked"
        and state.get("guardrail_stage") == "retrieved_policy"
    )

    if retrieved_policy_blocked:
        reason = (
            state.get("guardrail_reason")
            or "retrieved_policy_injection_detected"
        )

        record = create_human_escalation(
            customer_ref=state.get("customer_id", ""),
            order_ref=state.get("order_id") or "",
            issue_summary=state.get("customer_message", ""),
            escalation_reason=reason,
            priority="high",
        )

        message = (
            "We couldn't safely verify the policy information for your "
            "request. No refund or replacement has been created. "
            "Your case has been escalated for human review."
        )

        action_result = dict(state.get("action_result") or {})
        action_result["response"] = message

        return {
            "escalation_reason": reason,
            "escalation_result": {
                "agent": "retrieved_policy_guardrail",
                "escalation_required": True,
                "escalation_reason": reason,
                "priority": "high",
                "result": record,
                "message": message,
            },
            "action_result": action_result,
            "final_response": message,
            "workflow_status": "retrieved_policy_guardrail_escalated",
            "audit_trail": [
                {
                    "node": "escalation",
                    "status": "created",
                    "reason": reason,
                    "source": "retrieved_policy_guardrail",
                }
            ],
        }

    # A reviewer budget failure must escalate deterministically,
    # regardless of the semantic escalation classifier's decision.
    if state.get("review_decision") == "budget_exhausted":
        reason = "review_budget_exhausted"

        record = create_human_escalation(
            customer_ref=state.get("customer_id", ""),
            order_ref=state.get("order_id") or "",
            issue_summary=state.get("customer_message", ""),
            escalation_reason=reason,
            priority="high",
        )

        message = (
            "The policy response could not be verified within the review "
            "limit. Your case has been escalated for human review."
        )

        action_result = dict(state.get("action_result") or {})
        action_result["response"] = message

        return {
            "escalation_reason": reason,
            "escalation_result": {
                "agent": "workflow_control",
                "escalation_required": True,
                "escalation_reason": reason,
                "priority": "high",
                "result": record,
                "message": message,
            },
            "action_result": action_result,
            "final_response": message,
            "workflow_status": "review_budget_exhausted_escalated",
            "audit_trail": [
                {
                    "node": "escalation",
                    "status": "created",
                    "reason": reason,
                }
            ],
        }

    # Normal semantic/deterministic escalation flow.
    result = run_escalation_agent(
        customer_id=state.get("customer_id", ""),
        order_id=state.get("order_id") or "",
        customer_message=state["customer_message"],
        sentiment=state.get("sentiment", "calm"),
        urgency=state.get("urgency", "low"),
    )

    escalation_required = result.get("escalation_required", False)

    if escalation_required:
        final_response = result.get(
            "message",
            "Your issue has been escalated for human review.",
        )

        # Keep action_result.response consistent with final_response.
        action_result = dict(state.get("action_result") or {})
        action_result["response"] = final_response

    else:
        final_response = state.get("final_response", "")
        action_result = state.get("action_result", {})

    return {
        "escalation_reason": result.get("escalation_reason") or "",
        "escalation_result": result,
        "action_result": action_result,
        "final_response": final_response,
        "workflow_status": (
            "escalation_created"
            if escalation_required
            else "escalation_not_required"
        ),
    }


# ---------------------------------------------------------
# 8. HUMAN APPROVAL NODE
# ---------------------------------------------------------

def human_approval_node(state: ShopSenseState) -> dict:
    pending_approvals = state.get("pending_approvals", [])

    if not pending_approvals:
        return {
            "approval_status": "not_required",
            "workflow_status": "approval_not_required",
        }

    # Pause workflow and request human decision.
    decision = interrupt(
        {
            "message": "Human approval is required.",
            "pending_approvals": pending_approvals,
            "instructions": (
                "Review the requests and respond with "
                "{'approved': True or False, 'approver': 'your_role'}."
            ),
        }
    )

    approved = decision.get("approved", False)
    approver = decision.get("approver")

    # Handle rejection.
    # No refund or replacement approval action is executed here.
    if not approved:
        return {
            "approval_status": "rejected",
            "approval_decision": decision,
            "approval_result": {
                "success": False,
                "message": "The human reviewer rejected the request.",
            },
            "workflow_status": "approval_rejected",
        }

    # Validate approver.
    if not approver:
        return {
            "approval_status": "invalid",
            "approval_decision": decision,
            "approval_result": {
                "success": False,
                "message": "An approver role is required.",
            },
            "workflow_status": "approval_invalid",
        }

    # Record the approval decision only.
    # Actual approval actions happen in the downstream node.
    return {
        "approval_status": "approved",
        "approval_decision": decision,
        "workflow_status": "approval_ready",
    }


# ---------------------------------------------------------
# 9. EXECUTE APPROVED ACTIONS NODE
# ---------------------------------------------------------

def execute_approved_actions_node(state: ShopSenseState) -> dict:
    decision = state.get("approval_decision", {})
    approver = decision.get("approver")
    pending_approvals = state.get("pending_approvals", [])

    # Defensive check: never execute without a valid approval decision.
    if not decision.get("approved") or not approver:
        return {
            "approval_status": "invalid",
            "approval_result": {
                "success": False,
                "message": "A valid approval decision is required.",
            },
            "workflow_status": "approval_invalid",
        }

    # Execute each pending approval only after human approval.
    results = []

    for request in pending_approvals:
        request_type = request.get("type")
        request_id = request.get("request_id")

        if not request_id:
            results.append(
                {
                    "success": False,
                    "reason": "Missing request ID.",
                }
            )
            continue

        if request_type == "refund":
            result = approve_refund(
                refund_id=request_id,
                approver=approver,
            )

        elif request_type == "replacement":
            result = approve_replacement(
                replacement_id=request_id,
                approver=approver,
            )

        else:
            result = {
                "success": False,
                "reason": "Unknown approval request type.",
            }

        results.append(result)

    # Determine overall approval outcome.
    all_successful = (
        bool(results)
        and all(result.get("success", False) for result in results)
    )

    return {
        "approval_status": (
            "approved"
            if all_successful
            else "approval_failed"
        ),
        "approval_decision": decision,
        "approval_result": {
            "success": all_successful,
            "results": results,
        },
        "workflow_status": (
            "approval_completed"
            if all_successful
            else "approval_failed"
        ),
    }