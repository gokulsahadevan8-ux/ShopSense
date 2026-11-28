import json
import os

from dotenv import load_dotenv
from app.llm_kpi import call_llm_with_kpi

from app.memory.semantic import save_fact


load_dotenv()

LLM_MODEL = os.getenv("LLM_MODEL")
LLM_SEMANTIC_TEMPERATURE = float(
    os.getenv("LLM_SEMANTIC_TEMPERATURE", "0")
)


def extract_customer_facts(
    customer_message: str,
    customer_id: str,
    session_id: str,
):
    """
    Extract stable customer preferences and facts.
    Save extracted facts in semantic memory.
    """

    system_prompt = """
    You are a customer memory extraction agent.

    Extract only stable customer preferences and facts
    explicitly expressed by the customer.

    Examples:
    - Preferred refund method
    - Preferred replacement over refund
    - Preferred contact method

    Do not extract:
    - Temporary complaints
    - One-time delivery issues
    - Assumptions about the customer
    - Facts not explicitly stated

    Return valid JSON only:

    {
        "facts": [
            {
                "fact_key": "preferred_refund_method",
                "fact_value": "Original payment method",
                "confidence": 0.95
            }
        ]
    }

    If no stable facts are present, return:
    {"facts": []}
    """

    response = call_llm_with_kpi(
        operation="semantic_fact_extraction",
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": customer_message},
        ],
        temperature=LLM_SEMANTIC_TEMPERATURE,
        response_format={"type": "json_object"},
    )

    content = response.choices[0].message.content
    data = json.loads(content)

    extracted_facts = data.get("facts", [])

    for fact in extracted_facts:
        fact_key = fact.get("fact_key")
        fact_value = fact.get("fact_value")
        confidence = fact.get("confidence", 0.8)

        if not fact_key or not fact_value:
            continue

        save_fact(
            user_id=customer_id,
            fact_key=fact_key,
            fact_value=fact_value,
            confidence=confidence,
            source_session_id=session_id,
        )

    return extracted_facts


if __name__ == "__main__":
    test_message = (
        "I generally prefer replacements over refunds. "
        "Please keep this preference in mind for future orders."
    )

    facts = extract_customer_facts(
        customer_message=test_message,
        customer_id="KW-C-00317",
        session_id="SEMANTIC-TEST-001",
    )

    print("\nEXTRACTED CUSTOMER FACTS:")
    for fact in facts:
        print(fact)