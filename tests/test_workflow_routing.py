from app.graph.workflow import (
    route_after_triage,
    route_after_policy_review,
    route_after_order_action,
    route_after_human_approval,
)


def test_triage_routes_recognized_agents_to_policy():
    for agent in ("policy_agent", "order_agent", "escalation_agent"):
        assert route_after_triage({"assigned_agent": agent}) == "policy"

    assert route_after_triage({"assigned_agent": "unknown"}) == "end"


def test_policy_review_routes():
    assert route_after_policy_review({"review_decision": "accept"}) == "order_action"
    assert route_after_policy_review({"review_decision": "revise"}) == "policy"
    assert route_after_policy_review({"review_decision": "budget_exhausted"}) == "escalation"
    assert route_after_policy_review({"review_decision": "unexpected"}) == "escalation"


def test_order_action_routes():
    assert route_after_order_action({"requires_human_approval": True}) == "approval"
    assert route_after_order_action({"requires_human_approval": False}) == "end"


def test_human_approval_routes():
    assert route_after_human_approval({"approval_status": "approved"}) == "execute"
    assert route_after_human_approval({"approval_status": "rejected"}) == "end"
