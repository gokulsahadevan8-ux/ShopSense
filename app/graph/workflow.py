import sqlite3
import logging
from pathlib import Path

from langfuse import Langfuse
from langfuse.types import MaskOtelSpansResult, OtelSpanPatch

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langfuse.langchain import CallbackHandler

from app.graph.state import ShopSenseState

from app.graph.nodes import (
    input_guardrail_node,
    triage_node,
    order_lookup_node,
    policy_rag_node,
    review_policy_node,
    order_action_node,
    escalation_node,
    human_approval_node,
    execute_approved_actions_node,
)


def route_after_input_guardrail(state: ShopSenseState) -> str:
    """Block detected input injection; otherwise continue to triage."""
    if state.get("guardrail_status") == "blocked":
        return "blocked"

    return "continue"


def route_after_triage(state: ShopSenseState) -> str:
    assigned_agent = state.get("assigned_agent", "")

    # Every recognised complaint must pass through Policy RAG.
    if assigned_agent in [
        "policy_agent",
        "order_agent",
        "escalation_agent",
    ]:
        return "policy"

    return "end"


def route_after_policy_rag(state: ShopSenseState) -> str:
    """Send blocked retrieved-policy content to escalation."""
    if (
        state.get("guardrail_status") == "blocked"
        and state.get("guardrail_stage") == "retrieved_policy"
    ):
        return "escalation"

    return "review"


def route_after_policy_review(state: ShopSenseState) -> str:
    """
    Route the reviewer decision.

    accept           -> continue to Order Actions
    revise           -> return to Policy RAG
    budget_exhausted -> escalate
    Unknown/invalid  -> escalate safely
    """
    decision = state.get("review_decision", "")

    if decision == "accept":
        return "order_action"

    if decision == "revise":
        return "policy"

    if decision == "budget_exhausted":
        return "escalation"

    # Fail closed if the reviewer returns an unexpected value.
    return "escalation"


def route_after_order_action(state: ShopSenseState) -> str:
    if state.get("requires_human_approval", False):
        return "approval"

    return "end"


def route_after_human_approval(state: ShopSenseState) -> str:
    # Execute approval actions only after a valid approval decision.
    if state.get("approval_status") == "approved":
        return "execute"

    # Rejected, invalid, or unnecessary approvals end the workflow.
    return "end"


def build_workflow(checkpointer=None):
    graph = StateGraph(ShopSenseState)

    # Register nodes
    graph.add_node("input_guardrail", input_guardrail_node)
    graph.add_node("triage", triage_node)
    graph.add_node("order_lookup", order_lookup_node)
    graph.add_node("policy", policy_rag_node)
    graph.add_node("review_policy", review_policy_node)
    graph.add_node("order_action", order_action_node)
    graph.add_node("escalation", escalation_node)
    graph.add_node("human_approval", human_approval_node)
    graph.add_node(
        "execute_approved_actions",
        execute_approved_actions_node,
    )

    # Run the input guardrail before any agent processing.
    graph.add_edge(START, "input_guardrail")

    graph.add_conditional_edges(
        "input_guardrail",
        route_after_input_guardrail,
        {
            "blocked": END,
            "continue": "triage",
        },
    )

    # Triage is followed by order lookup.
    graph.add_edge("triage", "order_lookup")

    # All recognised complaint types go to Policy RAG.
    graph.add_conditional_edges(
        "order_lookup",
        route_after_triage,
        {
            "policy": "policy",
            "end": END,
        },
    )

    # Blocked retrieved-policy content bypasses review and goes to escalation.
    # Only policy results that pass the guardrail reach the reviewer.
    graph.add_conditional_edges(
        "policy",
        route_after_policy_rag,
        {
            "escalation": "escalation",
            "review": "review_policy",
        },
    )

    # Reviewer controls whether to accept, revise, or escalate.
    graph.add_conditional_edges(
        "review_policy",
        route_after_policy_review,
        {
            "policy": "policy",
            "order_action": "order_action",
            "escalation": "escalation",
        },
    )

    # Order Actions Agent flows into Escalation Agent.
    graph.add_edge("order_action", "escalation")

    # Escalation Agent completes its evaluation.
    # Human approval is triggered when required.
    graph.add_conditional_edges(
        "escalation",
        route_after_order_action,
        {
            "approval": "human_approval",
            "end": END,
        },
    )

    # After the interrupt, route approved decisions to the
    # separate node that executes refund/replacement approvals.
    graph.add_conditional_edges(
        "human_approval",
        route_after_human_approval,
        {
            "execute": "execute_approved_actions",
            "end": END,
        },
    )

    # The action node runs only after approval and then ends.
    graph.add_edge("execute_approved_actions", END)

    return graph.compile(checkpointer=checkpointer)


def mask_sensitive_span_data(*, params):
    patches = {}

    for identifier, span in params.spans.items():
        attributes_to_delete = tuple(
            key
            for key in span.attributes
            if key in {
                "langfuse.observation.input",
                "langfuse.observation.output",
            }
            or key.startswith((
                "gen_ai.prompt.",
                "gen_ai.completion.",
            ))
        )

        if attributes_to_delete:
            patches[identifier] = OtelSpanPatch(
                delete_attributes=attributes_to_delete
            )

    return MaskOtelSpansResult(span_patches=patches)


class PrivacySafeCallbackHandler(CallbackHandler):
    """Keep Langfuse chain traces, but do not export chain state."""

    def on_chain_start(
        self,
        serialized,
        inputs,
        *,
        run_id,
        parent_run_id=None,
        tags=None,
        metadata=None,
        **kwargs,
    ):
        return super().on_chain_start(
            serialized,
            {},
            run_id=run_id,
            parent_run_id=parent_run_id,
            tags=tags,
            metadata=metadata,
            **kwargs,
        )

    def on_chain_end(
        self,
        outputs,
        *,
        run_id,
        parent_run_id=None,
        **kwargs,
    ):
        return super().on_chain_end(
            {},
            run_id=run_id,
            parent_run_id=parent_run_id,
            **kwargs,
        )


def build_persistent_workflow():
    project_root = Path(__file__).resolve().parents[2]

    database_folder = project_root / "data"
    database_folder.mkdir(parents=True, exist_ok=True)

    database_path = database_folder / "shopsense_workflow.sqlite"

    connection = sqlite3.connect(
        str(database_path),
        check_same_thread=False,
    )

    checkpointer = SqliteSaver(connection)
    checkpointer.setup()

    app = build_workflow(checkpointer)

    Langfuse(mask_otel_spans=mask_sensitive_span_data)
    langfuse_handler = PrivacySafeCallbackHandler()
    app = app.with_config({"callbacks": [langfuse_handler]})

    return app, connection


if __name__ == "__main__":
    app, connection = build_persistent_workflow()

    logging.getLogger(__name__).info(
        "ShopSense workflow compiled; SQLite checkpointing and Langfuse tracing enabled. "
        "Nodes registered: Input Guardrail, Triage, Order Lookup, Policy, "
        "Policy Reviewer, Order Actions, Escalation, Human Approval, Approved Actions."
    )

    connection.close()