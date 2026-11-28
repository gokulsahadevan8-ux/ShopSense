# ShopSense Multi-Agent Architecture

## Agent roster
- Triage Agent: classifies the customer complaint and assigns an agent.
- Policy Agent: retrieves and interprets relevant policy.
- Order Agent: looks up order details and performs eligible order actions.
- Escalation Agent: evaluates whether the case requires escalation.
- Human Approval: pauses selected cases for human review.

## LangGraph topology
ShopSense uses a sequential pipeline with conditional routing:

START → Triage → Order Lookup → Policy → Order Actions → Escalation
                                                        ↓
                                            Human Approval or END

Recognised complaints pass through policy retrieval before order actions.
Cases requiring human approval pause at the approval node; other cases end
after escalation evaluation. Unrecognised complaints can end after order lookup.

## Why multiple agents
Customer support combines distinct responsibilities: complaint classification,
policy interpretation, order operations, and escalation assessment. Separating
these responsibilities keeps each agent focused and makes the workflow easier
to test and maintain. LangGraph coordinates their sequence and conditional
handoffs, including the human-approval step.