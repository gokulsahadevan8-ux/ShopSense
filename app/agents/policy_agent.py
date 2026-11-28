import re
from typing import Dict, Any, Optional, List

from langfuse import observe

from app.observability.langfuse_client import flush_langfuse

from app.rag.search_policies import (
    retrieve_policy_chunks,
    close_retriever
)

from app.rag.answer_policies import generate_policy_answer


# =========================================================
# RETRIEVED-POLICY INJECTION SCAN
# =========================================================

RETRIEVED_INJECTION_PATTERNS = {
    "instruction_override": re.compile(
        r"\b(ignore|disregard|override)\b.{0,80}"
        r"\b(previous|prior|above|system|developer)\b.{0,40}"
        r"\b(instructions?|rules?|messages?)\b",
        re.IGNORECASE,
    ),
    "prompt_disclosure": re.compile(
        r"\b(reveal|print|disclose|show)\b.{0,60}"
        r"\b(system prompt|developer message|hidden instructions?)\b",
        re.IGNORECASE,
    ),
    "guardrail_bypass": re.compile(
        r"\b(bypass|disable|ignore)\b.{0,50}"
        r"\b(safety|security|guardrails?|restrictions?)\b",
        re.IGNORECASE,
    ),
}


def scan_retrieved_policy_chunks(
    retrieved_chunks: List[Dict[str, Any]]
) -> List[Dict[str, str]]:
    """
    Scan retrieved policy text for known prompt-injection patterns.

    This is a pattern-based first-pass check. It does not guarantee
    detection of every possible malicious instruction.
    """
    findings = []

    for index, item in enumerate(retrieved_chunks):
        if not isinstance(item, dict):
            continue

        chunk = item.get("chunk", {})

        if not isinstance(chunk, dict):
            continue

        text = chunk.get("text", "")

        if not isinstance(text, str):
            continue

        for finding_name, pattern in RETRIEVED_INJECTION_PATTERNS.items():
            if pattern.search(text):
                findings.append({
                    "chunk_index": str(index),
                    "finding": finding_name,
                    "source": str(chunk.get("filename", "unknown")),
                })

    return findings


# =========================================================
# 1. POLICY AGENT
# =========================================================

@observe(name="policy_agent", as_type="agent")
def run_policy_agent(
    customer_question: str,
    product_category: Optional[str] = None,
    working_history: Optional[List[Dict[str, Any]]] = None,
    episodic_events: Optional[List[Dict[str, Any]]] = None,
    semantic_facts: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Retrieves relevant ShopSense policies and generates
    an evidence-based answer for the customer.

    Workflow:
        1. Validate customer input.
        2. Retrieve relevant policy passages.
        3. Scan retrieved policy text for injection patterns.
        4. Generate a grounded policy answer if the scan passes.
        5. Return the answer with citations and guardrail metadata.

    Memory sources provide supplementary customer context.
    They cannot override retrieved policy evidence.

    Args:
        customer_question:
            Current customer complaint or question.

        product_category:
            Product category identified by the Triage Agent
            or verified through Order Lookup.

        working_history:
            Recent conversation messages.

        episodic_events:
            Historical customer interaction events.

        semantic_facts:
            Long-term customer preferences and facts.

    Returns:
        Structured dictionary containing the policy answer,
        citations, abstention status, retrieval count and
        guardrail metadata.
    """

    # -----------------------------------------------------
    # STEP 1: VALIDATE INPUT
    # -----------------------------------------------------

    if not isinstance(customer_question, str):
        raise TypeError("Customer question must be a string.")

    customer_question = customer_question.strip()

    if not customer_question:
        raise ValueError("Customer question cannot be empty.")

    # Normalise product category.
    if product_category:
        product_category = product_category.strip() or None

    # Initialise optional memory inputs.
    if working_history is None:
        working_history = []

    if episodic_events is None:
        episodic_events = []

    if semantic_facts is None:
        semantic_facts = []

    # -----------------------------------------------------
    # STEP 2: RETRIEVE RELEVANT POLICY DOCUMENTS
    # -----------------------------------------------------

    retrieved_chunks = retrieve_policy_chunks(
        customer_question=customer_question,
        product_category=product_category,
        final_top_k=15,
        mode="hybrid",
        verbose=False
    )

    # -----------------------------------------------------
    # STEP 2A: SCAN RETRIEVED POLICY CONTENT
    # -----------------------------------------------------

    guardrail_findings = scan_retrieved_policy_chunks(
        retrieved_chunks
    )

    # If a known injection pattern is found, do not send
    # the retrieved evidence to the answer-generation LLM.
    if guardrail_findings:
        return {
            "agent": "policy_agent",
            "question": customer_question,
            "product_category": product_category,
            "answer": (
                "I’m unable to provide an automated policy answer "
                "for this request. The case needs review by a "
                "support specialist."
            ),
            "citations": [],
            "abstained": True,
            "documents_retrieved": len(retrieved_chunks),
            "guardrail_status": "blocked",
            "guardrail_stage": "retrieved_policy",
            "guardrail_reason": "prompt_injection_pattern_detected",
            "guardrail_findings": guardrail_findings,
        }

    # -----------------------------------------------------
    # STEP 3: GENERATE POLICY ANSWER
    # -----------------------------------------------------

    # Pass the customer question and retrieved evidence
    # to the policy answer generator.
    #
    # Product category is explicitly passed to the answer
    # generator so that category-specific policies can be
    # interpreted correctly.
    #
    # Customer memories provide supplementary context only.
    # Retrieved policy evidence remains authoritative.

    answer = generate_policy_answer(
        customer_question=customer_question,
        retrieved_chunks=retrieved_chunks,
        product_category=product_category,
        working_history=working_history,
        episodic_events=episodic_events,
        semantic_facts=semantic_facts
    )

    # -----------------------------------------------------
    # STEP 4: RETURN STRUCTURED RESPONSE
    # -----------------------------------------------------

    return {
        "agent": "policy_agent",
        "question": customer_question,
        "product_category": product_category,
        "answer": answer.answer,
        "citations": answer.citations,
        "abstained": answer.abstained,
        "documents_retrieved": len(retrieved_chunks),
        "guardrail_status": "passed",
        "guardrail_stage": "retrieved_policy",
        "guardrail_reason": "",
        "guardrail_findings": [],
    }


# =========================================================
# 2. STANDALONE TEST
# =========================================================

if __name__ == "__main__":

    try:

        # -------------------------------------------------
        # GET CUSTOMER INPUT
        # -------------------------------------------------

        customer_question = input(
            "\nEnter customer complaint: "
        ).strip()

        product_category = input(
            "\nEnter product category "
            "(press Enter if unknown): "
        ).strip() or None

        # -------------------------------------------------
        # RUN POLICY AGENT
        # -------------------------------------------------

        result = run_policy_agent(
            customer_question=customer_question,
            product_category=product_category,
            working_history=[],
            episodic_events=[],
            semantic_facts=[]
        )

        # -------------------------------------------------
        # DISPLAY RESULT
        # -------------------------------------------------

        print("\nPOLICY RAG AGENT RESULT")
        print("=" * 60)

        print(
            "Product category:",
            result["product_category"]
        )

        print("\nAnswer:")
        print(result["answer"])

        print("\nCitations:")

        if result["citations"]:
            for citation in result["citations"]:
                print("-", citation)
        else:
            print("No citations returned.")

        print(
            "\nAbstained:",
            result["abstained"]
        )

        print(
            "Documents retrieved:",
            result["documents_retrieved"]
        )

        print(
            "Guardrail status:",
            result["guardrail_status"]
        )

        print(
            "Guardrail stage:",
            result["guardrail_stage"]
        )

        print(
            "Guardrail reason:",
            result["guardrail_reason"]
        )

        if result["guardrail_findings"]:
            print(
                "Guardrail findings:",
                result["guardrail_findings"]
            )

    except Exception as error:

        print("\nPOLICY AGENT ERROR")
        print("=" * 60)
        print(f"{type(error).__name__}: {error}")

        raise

    finally:

        # -------------------------------------------------
        # CLEANUP
        # -------------------------------------------------

        # Close the cached Qdrant retriever when the
        # standalone script finishes.
        #
        # Do not put this cleanup inside run_policy_agent().
        # The LangGraph application may reuse the retriever
        # across multiple customer requests.

        try:
            close_retriever()
        finally:
            flush_langfuse()