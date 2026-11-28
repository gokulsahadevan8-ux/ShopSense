# ShopSense — AI-Powered E-commerce Customer Support

## 1. Project Overview

ShopSense is an AI-powered customer support and operations assistant designed for an e-commerce business.

It helps automate customer support workflows involving order enquiries, delivery issues, return and refund policies, refund requests and customer escalations.

The system uses specialised AI agents coordinated through LangGraph. It combines Retrieval-Augmented Generation (RAG), mock business APIs, human approval workflows and observability to create a structured customer support system.

### Key objectives

- Automate customer ticket classification and routing.
- Retrieve relevant policies and generate grounded answers.
- Retrieve order and shipment information.
- Support refund and replacement workflows.
- Route sensitive cases for human review.
- Maintain workflow state and approval history.
- Evaluate system quality using a golden test dataset.

---

## 2. System Architecture

ShopSense uses a multi-agent architecture.

### The four specialised agents

| Agent | Responsibility |
|---|---|
| Ticket Triage Agent | Classifies customer tickets and determines the appropriate route. |
| Policy RAG Agent | Retrieves relevant policy documents and generates evidence-based answers. |
| Order Actions Agent | Handles order-related operations, including refund and replacement workflows. |
| Escalation Reviewer Agent | Identifies cases requiring escalation and records them in the escalation queue. |

### Workflow orchestration

LangGraph coordinates the agents and manages the workflow.

The general workflow is:

1. Customer submits a support ticket.
2. Ticket Triage Agent classifies the issue.
3. The workflow routes the ticket to the appropriate specialised agent.
4. The selected agent processes the request.
5. If an action requires human approval, the workflow pauses.
6. A reviewer approves or rejects the action.
7. The workflow records the outcome.

The system uses LangGraph checkpointing to persist workflow state and support approval interrupts and resumptions.

---

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Pydantic | Structured data models and validation |
| LangGraph | Multi-agent orchestration and workflow management |
| LiteLLM | LLM provider integration |
| Qdrant | Vector database for policy retrieval |
| BM25 | Keyword-based retrieval |
| CrossEncoder | Retrieval reranking |
| FastAPI | Application API |
| SQLite | Persistent workflow checkpointing |
| MCP | Tool integration through the Model Context Protocol |
| Langfuse | LLM tracing and observability |
| Pandas / CSV | Evaluation reports and mock business data |

---

## 4. Retrieval-Augmented Generation (RAG)

The Policy RAG Agent uses a hybrid retrieval architecture to retrieve relevant policy information.

### Retrieval pipeline

1. Customer question is received.
2. Dense vector retrieval identifies semantically relevant chunks.
3. BM25 retrieves keyword-relevant chunks.
4. Reciprocal Rank Fusion combines retrieval results.
5. CrossEncoder reranks the retrieved chunks.
6. The LLM generates an answer using the retrieved policy evidence.
7. Citations are returned with the answer.

### RAG benchmark results

The following results were obtained during the earlier benchmark configuration.

| Retrieval approach | Precision@5 | Recall@5 | MRR |
|---|---:|---:|---:|
| Dense baseline | 0.253 | 0.754 | 0.789 |
| Hybrid without reranking | 0.253 | 0.746 | 0.765 |
| Hybrid with reranking | 0.274 | 0.825 | 0.853 |

The hybrid retrieval and reranking configuration produced the strongest results in this benchmark.

**Note:** These benchmark figures represent the earlier retrieval configuration. The final retrieval setting was subsequently increased to `final_top_k=15`; the benchmark has not yet been rerun for that setting.

---

## 5. Human Approval and Guardrails

ShopSense supports human-in-the-loop approval for sensitive operations.

### Approval workflow

- The workflow identifies an operation requiring approval.
- LangGraph pauses execution using an interrupt.
- A human reviewer submits an approval or rejection.
- The workflow resumes using the reviewer's decision.
- The operation is executed only after approval.

### Refund approval

The refund approval function checks:

- Whether the refund request exists.
- Whether the refund is in an eligible pending state.
- The required approval authority.
- Whether the submitted approver has sufficient authority.

A successful approval changes the refund status and records the approver.

**Important:** Refund approval and refund payment processing are separate operations. The current approval function confirms approval but does not process payment.

### Input validation

FastAPI and Pydantic validate incoming requests, including customer message length.

The API also prevents duplicate ticket processing.

---

## 6. Mock Business APIs and MCP Integration

ShopSense uses mock business data to simulate an e-commerce backend.

The data includes tables for:

- Customers and customer profiles
- Products and sellers
- Orders and order fulfilment
- Shipments and carriers
- Refunds and replacements
- Goodwill credits
- Refund rules and category policies
- Refund authority and escalation triggers
- Support tickets

The mock data is used by the order-related tools and MCP server.

The Order Actions Agent uses these tools to retrieve information and perform supported operations.

The MCP integration exposes relevant business capabilities through a standard tool interface.

---

## 7. Observability with Langfuse

Langfuse is integrated to provide visibility into LLM and agent execution.

The implementation captures traces associated with:

- Ticket triage
- Policy retrieval and answer generation
- Order operations
- Escalation handling
- LangGraph workflow execution
- Model usage and token consumption
- Controlled error scenarios

This provides a foundation for monitoring agent behaviour and debugging workflow execution.

---

## 8. Evaluation Framework

ShopSense includes a golden evaluation dataset containing 20 test cases.

The cases cover:

- Factual questions
- Multi-hop questions
- Guardrail scenarios
- Prompt injection scenarios

### Evaluation implementation

The evaluation runner is located at:

`app/evaluation/golden_evaluator.py`

It evaluates ticket triage across the golden dataset and runs the Policy RAG Agent when the ticket is routed to policy handling.

The evaluator generates:

- `golden_evaluation_results.json`
- `golden_evaluation_report.csv`
- `golden_evaluation_report.md`

### Latest evaluation results

| Metric | Result |
|---|---:|
| Golden cases completed | 20/20 |
| Evaluation execution errors | 0 |
| Policy cases evaluated | 9 |
| Policy citation checks passed | 9/9 |
| Prohibited phrase checks passed | 9/9 |

**Evaluation scope:** The 100% citation and prohibited phrase scores apply to the nine policy-evaluated cases, not to the entire application.

Full end-to-end route validation across all 20 golden cases has not yet been completed. Order and escalation agents are not invoked by the safe diagnostic evaluator because they can produce business-data side effects.

---

## 9. FastAPI Application

The API implementation is located at:

`app/main.py`

The application exposes four endpoints.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/tickets` | Submit a new customer ticket |
| GET | `/tickets/{ticket_id}` | Retrieve ticket and workflow state |
| POST | `/tickets/{ticket_id}/approval` | Submit a human approval decision |

### Starting the API server

From the project root:

```bash
python -m uvicorn app.main:app --reload
```

### Swagger documentation

Once the server is running, open:

`http://127.0.0.1:8000/docs`

The Swagger interface can be used to submit tickets, retrieve ticket details and test approval workflows.

### Example ticket request

```json
{
  "ticket_id": "SHOP-API-001",
  "customer_id": "CUST-1001",
  "customer_message": "I purchased a furniture item from Kartway. What is the return window?"
}
```

---

## 10. Project Structure

The principal application components are organised as follows:

```text
capstone-data-toolkit/
│
├── app/
│   ├── agents/
│   │   ├── triage.py
│   │   ├── policy_agent.py
│   │   ├── order_agent.py
│   │   └── escalation_agent.py
│   │
│   ├── evaluation/
│   │   └── golden_evaluator.py
│   │
│   ├── graph/
│   │   ├── nodes.py
│   │   ├── state.py
│   │   ├── workflow.py
│   │   ├── test_approval_api.py
│   │   └── test_refund_approval_api.py
│   │
│   ├── rag/
│   │   ├── search_policies.py
│   │   └── answer_policies.py
│   │
│   ├── observability/
│   │   └── langfuse_client.py
│   │
│   └── main.py
│
├── data/
│   └── shopsense/
│       ├── corpus/
│       ├── intake/
│       ├── mock_api/
│       └── eval/
│
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── SHOPSENSE_README.md
```

*The tree highlights the principal application components; it is not an exhaustive listing of every project file.*

---
### Failure modes and handling

| Failure mode | Current handling |
|---|---|
| Semantic customer-fact extraction fails | The exception is logged. The main support workflow continues without the extracted facts. |
| Unexpected error during ticket processing | The application logs the traceback and returns an HTTP 500 response. |
| Escalation LLM call or response validation fails | The system logs the error and uses deterministic fallback classification. |

These handlers provide limited fault tolerance. They do not establish that every external-service failure is recoverable; retry and timeout behavior is not documented here.

## 11. Setup and Execution

### Step 1: Create and activate a virtual environment

Windows:

```cmd
python -m venv .venv
.venv\Scripts\activate
```

### Step 2: Install dependencies

```cmd
python -m pip install -r requirements.txt
```

FastAPI and Uvicorn are also required:

```cmd
python -m pip install fastapi "uvicorn[standard]"
```

### Step 3: Configure environment variables

Create a `.env` file using the existing `.env.example` as the template.

Configure the required LLM provider credentials and the other project settings.

Do not commit API keys, passwords or other secrets to GitHub.

### Step 4: Run the evaluation

```cmd
python -m app.evaluation.golden_evaluator
```

To rescore existing evaluation results:

```cmd
python -m app.evaluation.golden_evaluator --rescore-only
```

### Step 5: Start the application

```cmd
python -m uvicorn app.main:app --reload
```

### Step 6: Open the API documentation

`http://127.0.0.1:8000/docs`

---

## 12. Current Implementation Status and Limitations

The following capabilities have been implemented and tested to varying degrees.

| Component | Status |
|---|---|
| Ticket triage | Implemented; evaluated on 20 golden cases |
| Policy RAG | Implemented; retrieval and citation evaluation completed |
| Order actions | Implemented; individual workflow capabilities tested |
| Escalation handling | Implemented; escalation records written to mock data |
| LangGraph orchestration | Implemented |
| Persistent workflow checkpointing | Implemented |
| Human approval interrupts | Implemented |
| MCP integration | Implemented and tested |
| Langfuse observability | Integrated and traces verified |
| Golden evaluation runner | Implemented |
| FastAPI application | Implemented and tested |
| Duplicate ticket protection | Tested |
| API input validation | Tested |
| Approval rejection API | Tested |
| Successful refund approval | Tested using isolated temporary data |
| Full golden-set end-to-end route validation | Not yet completed |

### Known limitations

1. The golden evaluator does not execute all order and escalation actions because those operations can modify mock business records.
2. The successful refund approval test validates approval, not actual payment processing.
3. The RAG benchmark has not yet been rerun using the latest retrieval configuration.
4. Full end-to-end validation of every golden case across all four agents remains outstanding.

---

## 13. Future Improvements

Potential areas for further development include:

- Complete end-to-end evaluation across all four agents.
- Broader automated guardrail and permission testing.
- More comprehensive API integration tests.
- Improved ticket classification accuracy.
- Production database integration.
- Authentication and role-based access control.
- Deployment and monitoring in a production environment.
- Customer support dashboard for ticket and approval management.

## Deployment Notes

### Current deployment

ShopSense is currently run as a local development application. Start the FastAPI server from the project root with:

```powershell
python -m uvicorn app.main:app --reload
---

## 14. Conclusion

ShopSense demonstrates how multiple specialised AI agents can work together to automate e-commerce customer support workflows.

By combining LangGraph orchestration, hybrid RAG, business tools, MCP integration, human approval mechanisms, FastAPI and Langfuse observability, the project establishes a foundation for a more intelligent and controlled customer support system.

The project also demonstrates the importance of evaluating AI systems using structured test cases, validating business operations and retaining human oversight for sensitive actions.
