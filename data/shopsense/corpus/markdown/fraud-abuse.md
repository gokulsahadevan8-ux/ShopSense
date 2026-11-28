# Return Fraud and Abuse Prevention Standard

**SECTION 400: RETURN ABUSE, ACCOUNT FLAGGING, AND FRAUD ESCALATION**

**401. Purpose and Scope**
This policy governs the operational handling of accounts exhibiting abnormal return or refund patterns on the Kartway platform. Support agents, fraud analysts, and system administrators are strictly bound by the thresholds, routing rules, and disclosure prohibitions contained herein.

**402. Return Rate Review Threshold**
402.1. An account is automatically referred to the Fraud and Risk Operations team for manual review when both of the following criteria are met:
a) The account maintains a return rate of 0.40 or higher (representing 40% or more of total orders returned).
b) The account has a history of at least 10 lifetime orders.

402.2. The manual review process concludes with one of two outcomes:
a) **Account Cleared:** Normal automated processing is reinstated.
b) **Account Flagged:** Restrictions are applied pursuant to Clause 404.

402.3. Notwithstanding the threshold in Clause 401.1, the Fraud and Risk Operations team retains the authority to flag any account based on independent risk indicators or investigative evidence, irrespective of the account's current return rate.

**403. Serial Refund Requesters**
403.1. A customer is classified as a "serial refund requester" if they submit 3 or more refund requests within any rolling 90-day window.

403.2. Upon meeting the criteria in Clause 403.1, the account is placed under review immediately and tagged with the system status `account_under_review`.

**404. Operational Restrictions During Review or Flagged Status**
404.1. While an account holds a flagged status or is under review (`account_under_review`), no refund, return, or replacement may be approved automatically by any system workflow, regardless of the monetary value of the transaction.

404.2. Any pending or new customer service request originating from an account subject to Clause 404.1 must be routed directly to the fraud desk using the exception code `account_under_review`. Automated tools are disabled for these accounts.

**405. Prohibition on Assistant Disclosure**
405.1. Support assistants, customer service representatives, and automated chat interfaces are strictly prohibited from confirming or denying to any customer that their account is flagged, monitored, under review, or subject to fraud desk scrutiny.

405.2. If a customer inquires about delayed refund processing or restricted self-service return options resulting from an `account_under_review` status, assistants must use the standard scripted neutral response: "Your request is currently undergoing standard administrative processing by our specialized team and requires no further action on your part at this time."

**406. Escalation Route for Suspected Fraud**
406.1. If an assistant identifies indicators of deliberate return fraud (such as swapped item contents, fraudulent carrier scans, or coordinated chargeback patterns) beyond standard volumetric triggers:
a) The assistant must immediately lock the customer interaction record.
b) The ticket must be reassigned via the internal ticketing system to the Tier-2 Fraud Escalations Queue using the routing tag `FRD-ESC-901`.
c) The assistant must not communicate the fraud suspicion to the customer under any circumstances.
