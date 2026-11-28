import csv
from pathlib import Path
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Optional, Any, Dict, List
from uuid import uuid4
import logging

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from langgraph.types import Command

from app.graph.workflow import build_persistent_workflow
from app.order_tools import lookup_customer

# --------------------------------------------------
# MEMORY IMPORTS
# --------------------------------------------------

from app.memory.database import initialize_database

from app.memory.working import (
    save_message,
    get_recent_history
)

from app.memory.episodic import (
    save_event,
    get_recent_events
)

from app.memory.semantic import (
    save_fact,
    get_customer_facts
)

from app.memory.semantic_extractor import (
    extract_customer_facts
)


# --------------------------------------------------
# LOGGING AND KPI METRICS
# --------------------------------------------------

logger = logging.getLogger(__name__)

KPI_FILE = Path(__file__).resolve().parent.parent / "workflow_kpis.csv"


def record_kpi(
    operation: str,
    latency_ms: float,
    status: str,
    error_type: str = "",
):
    file_exists = KPI_FILE.exists() and KPI_FILE.stat().st_size > 0

    with KPI_FILE.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["operation", "latency_ms", "status", "error_type"],
        )

        if not file_exists:
            writer.writeheader()

        writer.writerow({
            "operation": operation,
            "latency_ms": latency_ms,
            "status": status,
            "error_type": error_type,
        })


def invoke_with_metrics(workflow, state: dict, config: dict, operation: str):
    started_at = perf_counter()

    try:
        result = workflow.invoke(state, config=config)
        elapsed_ms = round((perf_counter() - started_at) * 1000, 2)

        record_kpi(operation, elapsed_ms, "success")
        logger.info(
            "Workflow run completed; operation=%s latency_ms=%s",
            operation,
            elapsed_ms,
        )
        return result

    except Exception as exc:
        elapsed_ms = round((perf_counter() - started_at) * 1000, 2)

        record_kpi(operation, elapsed_ms, "failure", type(exc).__name__)
        logger.error(
            "Workflow run failed; operation=%s latency_ms=%s exception_type=%s",
            operation,
            elapsed_ms,
            type(exc).__name__,
        )
        raise


# --------------------------------------------------
# 1. APPLICATION STARTUP AND SHUTDOWN
# --------------------------------------------------

@asynccontextmanager
async def lifespan(api: FastAPI):

    initialize_database()

    workflow, connection = build_persistent_workflow()

    api.state.workflow = workflow
    api.state.database_connection = connection

    logger.info("ShopSense API started successfully.")
    logger.info("Working memory database initialized.")
    logger.info("Episodic memory initialized.")
    logger.info("Semantic memory initialized.")
    logger.info("LangGraph checkpointing enabled.")

    try:
        yield

    finally:
        connection.close()
        logger.info("ShopSense API shut down.")


app = FastAPI(
    title="ShopSense API",
    description="Multi-agent customer support and order operations API",
    version="1.0.0",
    lifespan=lifespan
)


# --------------------------------------------------
# 2. REQUEST MODELS
# --------------------------------------------------

class TicketRequest(BaseModel):

    ticket_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    customer_id: str

    customer_message: str = Field(
        min_length=3,
        max_length=5000
    )

    order_id: Optional[str] = None


class MessageRequest(BaseModel):

    customer_id: str

    customer_message: str = Field(
        min_length=3,
        max_length=5000
    )

    order_id: Optional[str] = None


class ApprovalRequest(BaseModel):

    approved: bool

    approver: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=100
    )


# --------------------------------------------------
# 3. HELPER FUNCTIONS
# --------------------------------------------------

def get_workflow(api: FastAPI):

    workflow = getattr(api.state, "workflow", None)

    if workflow is None:
        raise HTTPException(
            status_code=503,
            detail="ShopSense workflow is not available."
        )

    return workflow


def format_ticket_response(ticket_id: str, values: dict):

    return {
        "ticket_id": ticket_id,
        "customer_id": values.get("customer_id"),
        "customer_message": values.get("customer_message"),
        "issue_type": values.get("issue_type"),
        "sentiment": values.get("sentiment"),
        "urgency": values.get("urgency"),
        "assigned_agent": values.get("assigned_agent"),
        "final_response": values.get("final_response"),
        "policy_citations": values.get("policy_citations", []),
        "action_result": values.get("action_result"),
        "pending_approvals": values.get("pending_approvals", []),
        "approval_status": values.get("approval_status"),
        "approval_result": values.get("approval_result"),
        "escalation_result": values.get("escalation_result"),
        "workflow_status": values.get("workflow_status")
    }


def validate_customer(customer_id: str):

    customer = lookup_customer(customer_id)

    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Customer reference not found."
        )

    return customer


# --------------------------------------------------
# 4. WORKING MEMORY HELPERS
# --------------------------------------------------

def save_assistant_response(
    customer_id: str,
    session_id: str,
    response: Optional[str]
):

    if response and response.strip():

        save_message(
            user_id=customer_id,
            session_id=session_id,
            role="assistant",
            content=response
        )


def save_conversation_turn(
    customer_id: str,
    session_id: str,
    customer_message: str,
    assistant_response: Optional[str]
):

    save_message(
        user_id=customer_id,
        session_id=session_id,
        role="user",
        content=customer_message
    )

    save_assistant_response(
        customer_id=customer_id,
        session_id=session_id,
        response=assistant_response
    )


# --------------------------------------------------
# 5. EPISODIC MEMORY HELPERS
# --------------------------------------------------

def save_episodic_event(
    customer_id: str,
    ticket_id: str,
    customer_message: str,
    result: dict
):
    save_event(
        user_id=customer_id,
        session_id=ticket_id,

        event_type=result.get(
            "issue_type",
            "customer_interaction"
        ),

        event_description=(
            f"Customer reported: {customer_message}. "
            f"ShopSense response: "
            f"{result.get('final_response', '')}"
        ),

        metadata={
            "ticket_id": ticket_id,
            "order_id": result.get("order_id"),
            "issue_type": result.get("issue_type"),
            "assigned_agent": result.get("assigned_agent"),
            "workflow_status": result.get("workflow_status"),
            "policy_citations": result.get(
                "policy_citations", []
            )
        }
    )


# --------------------------------------------------
# 6. SEMANTIC MEMORY HELPERS
# --------------------------------------------------

def retrieve_and_update_semantic_memory(
    customer_id: str,
    customer_message: str,
    session_id: str
):
    """
    Retrieve existing customer facts,
    extract new facts from the current message,
    save them and retrieve the updated facts.
    """

    # Retrieve existing facts first.
    semantic_facts = get_customer_facts(
        user_id=customer_id
    )

    logger.info(
        "Retrieved existing semantic memory facts: %s",
        len(semantic_facts)
    )

    # Extract and store new stable customer facts.
    try:

        extracted_facts = extract_customer_facts(
            customer_message=customer_message,
            customer_id=customer_id,
            session_id=session_id
        )

        # Do not log the extracted fact contents.
        logger.info(
            "Semantic memory extraction completed; extracted fact count: %s",
            len(extracted_facts) if extracted_facts else 0
        )

    except Exception:
        # Do not log exception details or customer content.
        # Memory extraction failure should not prevent
        # the main support workflow.
        logger.warning(
            "Semantic memory extraction failed; continuing workflow."
        )

    # Retrieve facts again to include new facts.
    semantic_facts = get_customer_facts(
        user_id=customer_id
    )

    logger.info(
        "Retrieved updated semantic memory facts: %s",
        len(semantic_facts)
    )

    return semantic_facts


# --------------------------------------------------
# 7. PREPARE LANGGRAPH STATE
# --------------------------------------------------

def prepare_ticket_state(
    ticket_id: str,
    customer_id: str,
    customer_message: str,
    order_id: Optional[str],
    working_history: list,
    episodic_events: Optional[List[Dict[str, Any]]] = None,
    semantic_facts: Optional[List[Dict[str, Any]]] = None
) -> dict:

    return {

        # Ticket information
        "ticket_id": ticket_id,
        "customer_id": customer_id,
        "customer_message": customer_message,
        "order_id": order_id,

        # Working memory
        "session_id": ticket_id,
        "working_history": working_history,

        # Episodic memory
        "episodic_events": episodic_events or [],

        # Semantic memory
        "semantic_facts": semantic_facts or [],

        # Triage results
        "issue_type": "",
        "sentiment": "",
        "urgency": "",
        "assigned_agent": "",
        "product_category": None,

        # Policy results
        "policy_answer": "",
        "policy_citations": [],
        "policy_abstained": False,

        # Order lookup
        "order_details": {},
        "order_lookup_status": "",

        # Order actions
        "action_result": {},

        # Human approval
        "pending_approvals": [],
        "approval_status": "",
        "approval_decision": {},
        "approval_result": {},

        # Escalation
        "escalation_reason": "",
        "escalation_result": {},

        # Workflow
        "requires_human_approval": False,
        "final_response": "",
        "workflow_status": ""
    }


# --------------------------------------------------
# 8. HEALTH ENDPOINT
# --------------------------------------------------

@app.get("/health")
def health_check():

    get_workflow(app)

    return {
        "status": "healthy",
        "service": "ShopSense API"
    }


# --------------------------------------------------
# 9. CREATE A CUSTOMER TICKET
# --------------------------------------------------

@app.post("/tickets")
def create_ticket(request: TicketRequest):

    validate_customer(request.customer_id)

    workflow = get_workflow(app)

    session_id = request.ticket_id

    config = {
        "configurable": {
            "thread_id": request.ticket_id
        },
        "metadata": {
            "langfuse_user_id": request.customer_id,
            "langfuse_session_id": session_id,
        },
        "recursion_limit": 25
    }

    # Prevent duplicate ticket creation.
    existing_state = workflow.get_state(config)

    if existing_state.values:
        raise HTTPException(
            status_code=409,
            detail="This ticket ID has already been processed."
        )

    try:

        # A. Retrieve working memory.
        working_history = get_recent_history(
            user_id=request.customer_id,
            session_id=session_id,
            max_tokens=1000
        )

        logger.info(
            "Retrieved working memory messages: %s",
            len(working_history)
        )

        # B. Retrieve episodic memory.
        episodic_events = get_recent_events(
            user_id=request.customer_id,
            limit=10
        )

        logger.info(
            "Retrieved episodic memory events: %s",
            len(episodic_events)
        )

        # C. Retrieve and update semantic memory.
        semantic_facts = retrieve_and_update_semantic_memory(
            customer_id=request.customer_id,
            customer_message=request.customer_message,
            session_id=session_id
        )

        # D. Prepare workflow state.
        initial_state = prepare_ticket_state(
            ticket_id=request.ticket_id,
            customer_id=request.customer_id,
            customer_message=request.customer_message,
            order_id=request.order_id,
            working_history=working_history,
            episodic_events=episodic_events,
            semantic_facts=semantic_facts
        )

        # E. Execute workflow.
        result = invoke_with_metrics(
            workflow,
            initial_state,
            config,
            operation="new_ticket",
        )

        # F. Save working memory.
        save_conversation_turn(
            customer_id=request.customer_id,
            session_id=session_id,
            customer_message=request.customer_message,
            assistant_response=result.get("final_response")
        )

        # G. Save episodic memory.
        save_episodic_event(
            customer_id=request.customer_id,
            ticket_id=request.ticket_id,
            customer_message=request.customer_message,
            result=result
        )

        response = format_ticket_response(
            request.ticket_id,
            result
        )

        # Include pending interrupt information.
        interrupts = result.get("__interrupt__", [])

        if interrupts:
            response["interrupts"] = [
                item.value for item in interrupts
            ]

        return response

    except HTTPException:
        raise

    except Exception as exc:
        logger.error(
            "Ticket processing failed; exception_type=%s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Ticket processing failed."
        )


# --------------------------------------------------
# 10. ADD A FOLLOW-UP CUSTOMER MESSAGE
# --------------------------------------------------

@app.post("/tickets/{ticket_id}/messages")
def add_ticket_message(
    ticket_id: str,
    request: MessageRequest,
    api_request: Request
):

    validate_customer(request.customer_id)

    workflow = get_workflow(api_request.app)

    config = {
        "configurable": {
            "thread_id": ticket_id
        },
        "metadata": {
            "langfuse_user_id": request.customer_id,
            "langfuse_session_id": ticket_id,
        },
        "recursion_limit": 25
    }

    try:

        # A. Retrieve the existing ticket.
        snapshot = workflow.get_state(config)

        if not snapshot.values:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found."
            )

        previous_state = snapshot.values

        # B. Verify ticket ownership.
        if previous_state.get("customer_id") != request.customer_id:
            raise HTTPException(
                status_code=403,
                detail="This ticket does not belong to this customer."
            )

        # C. Check for pending workflow actions.
        if snapshot.next:
            raise HTTPException(
                status_code=409,
                detail=(
                    "The ticket is awaiting workflow completion "
                    "or human approval. Resolve the pending action first."
                )
            )

        session_id = ticket_id

        # D. Retrieve working memory.
        working_history = get_recent_history(
            user_id=request.customer_id,
            session_id=session_id,
            max_tokens=1000
        )

        logger.info(
            "Retrieved follow-up working memory messages: %s",
            len(working_history)
        )

        # E. Retrieve episodic memory.
        episodic_events = get_recent_events(
            user_id=request.customer_id,
            limit=10
        )

        logger.info(
            "Retrieved follow-up episodic memory events: %s",
            len(episodic_events)
        )

        # F. Retrieve and update semantic memory.
        semantic_facts = retrieve_and_update_semantic_memory(
            customer_id=request.customer_id,
            customer_message=request.customer_message,
            session_id=session_id
        )

        # G. Preserve existing order reference.
        order_id = (
            request.order_id
            if request.order_id is not None
            else previous_state.get("order_id")
        )

        # H. Prepare fresh workflow state.
        followup_state = prepare_ticket_state(
            ticket_id=ticket_id,
            customer_id=request.customer_id,
            customer_message=request.customer_message,
            order_id=order_id,
            working_history=working_history,
            episodic_events=episodic_events,
            semantic_facts=semantic_facts
        )

        # I. Invoke the same persistent LangGraph thread.
        result = invoke_with_metrics(
            workflow,
            followup_state,
            config,
            operation="follow_up",
        )

        # J. Save working memory.
        save_conversation_turn(
            customer_id=request.customer_id,
            session_id=session_id,
            customer_message=request.customer_message,
            assistant_response=result.get("final_response")
        )

        # K. Save episodic memory.
        save_episodic_event(
            customer_id=request.customer_id,
            ticket_id=ticket_id,
            customer_message=request.customer_message,
            result=result
        )

        response = format_ticket_response(
            ticket_id,
            result
        )

        interrupts = result.get("__interrupt__", [])

        if interrupts:
            response["interrupts"] = [
                item.value for item in interrupts
            ]

        return response

    except HTTPException:
        raise

    except Exception as exc:
        logger.error(
            "Follow-up message processing failed; exception_type=%s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Follow-up message processing failed."
        )


# --------------------------------------------------
# 11. RETRIEVE A TICKET
# --------------------------------------------------

@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: str):

    workflow = get_workflow(app)

    config = {
        "configurable": {
            "thread_id": ticket_id
        }
    }

    try:

        snapshot = workflow.get_state(config)

        if not snapshot.values:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found."
            )

        response = format_ticket_response(
            ticket_id,
            snapshot.values
        )

        response["next_nodes"] = list(snapshot.next)

        return response

    except HTTPException:
        raise

    except Exception as exc:
        logger.error(
            "Ticket retrieval failed; exception_type=%s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve ticket."
        )


# --------------------------------------------------
# 12. HUMAN APPROVAL ENDPOINT
# --------------------------------------------------

@app.post("/tickets/{ticket_id}/approval")
def submit_approval(
    ticket_id: str,
    request: ApprovalRequest,
    api_request: Request
):

    workflow = get_workflow(api_request.app)

    config = {
        "configurable": {
            "thread_id": ticket_id
        },
        "recursion_limit": 25
    }

    try:

        # A. Retrieve existing workflow state.
        snapshot = workflow.get_state(config)

        if not snapshot.values:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found."
            )

        # Add trace metadata using the customer ID stored
        # in the existing workflow state.
        customer_id = snapshot.values.get("customer_id")

        config["metadata"] = {
            "langfuse_user_id": customer_id,
            "langfuse_session_id": ticket_id,
        }

        # B. Verify that approval is pending.
        if "human_approval" not in snapshot.next:
            raise HTTPException(
                status_code=409,
                detail="This ticket is not awaiting human approval."
            )

        # C. Validate approver identity.
        if request.approved and not request.approver:
            raise HTTPException(
                status_code=422,
                detail="An approver identity is required."
            )

        # D. Resume interrupted workflow.
        result = invoke_with_metrics(
            workflow,
            Command(
                resume={
                    "approved": request.approved,
                    "approver": request.approver,
                }
            ),
            config=config,
            operation="approval",
        )

        # E. Save updated assistant response.
        if customer_id:

            save_assistant_response(
                customer_id=customer_id,
                session_id=ticket_id,
                response=result.get("final_response")
            )

        return format_ticket_response(
            ticket_id,
            result
        )

    except HTTPException:
        raise

    except Exception as exc:
        logger.error(
            "Approval processing failed; exception_type=%s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Approval processing failed."
        )