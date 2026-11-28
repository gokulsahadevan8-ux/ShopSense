from app.graph import workflow


# Mock nodes so this test checks graph routing without calling real agents
# or creating any refund/replacement actions.
def fake_input_guardrail(state):
    return {"guardrail_status": "passed"}


def fake_triage(state):
    return {"assigned_agent": "policy_agent"}


def fake_order_lookup(state):
    return {}


def fake_policy_rag(state):
    return {
        "guardrail_status": "blocked",
        "guardrail_stage": "retrieved_policy",
    }


def fake_review_policy(state):
    return {"review_policy_was_called": True}


def fake_order_action(state):
    return {"order_action_was_called": True}


def fake_escalation(state):
    return {
        "escalation_was_called": True,
        "requires_human_approval": False,
    }


# Replace the real nodes before building the graph.
workflow.input_guardrail_node = fake_input_guardrail
workflow.triage_node = fake_triage
workflow.order_lookup_node = fake_order_lookup
workflow.policy_rag_node = fake_policy_rag
workflow.review_policy_node = fake_review_policy
workflow.order_action_node = fake_order_action
workflow.escalation_node = fake_escalation

app = workflow.build_workflow()
result = app.invoke({})

assert result.get("escalation_was_called") is True, (
    "FAIL: escalation node was not reached"
)
assert result.get("review_policy_was_called") is not True, (
    "FAIL: blocked result incorrectly reached review_policy"
)
assert result.get("order_action_was_called") is not True, (
    "FAIL: blocked result incorrectly reached order_action"
)

print("PASS: blocked retrieved-policy result reached escalation")
print("PASS: review_policy was bypassed")
print("PASS: order_action was bypassed")