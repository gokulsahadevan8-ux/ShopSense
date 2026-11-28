# Escalation Triggers and Customer Communication Standard

# KARTWAY OPERATIONAL POLICY MANUAL
## SECTION 4: ESCALATION TRIGGERS AND HUMAN INTERVENTION STANDARDS
**Document ID:** KW-POL-042  
**Effective Date:** 14 January 2025  
**Applies To:** All Customer Operations Agents, Team Leads, and Support Staff  

---

### 4.1 Purpose and Scope
This policy defines the mandatory operational triggers that require an automated or assisted support interaction on the Kartway platform to be routed to a human operator or specialized internal desk. Compliance with these routing rules is mandatory for all support personnel and automated workflow systems.

### 4.2 Definitions
For the purposes of this section, a "contact" is defined as any inbound communication initiated by a customer via chat, email, or ticketing system regarding a specific order. A contact is classified as a "repeat contact" when the customer has already submitted two (2) or more prior inquiries concerning the exact same order identifier.

### 4.3 Mandatory Escalation Triggers
Support interactions meeting any of the criteria listed below shall be immediately routed to the designated team in accordance with the assigned escalation code. No autonomous resolution is permitted once a trigger is met.

#### 4.3.1 Trigger Code: `human_requested`
* **Condition:** The customer explicitly asks to speak with a human agent, person, or representative.
* **Routing Destination:** `agent`
* **Action:** The system or agent must immediately transfer the session to an available human agent within one hundred twenty (120) seconds of the request.

#### 4.3.2 Trigger Code: `angry_or_abusive`
* **Condition:** The interaction involves abusive language, profanity, or a customer who is plainly angry, hostile, or threatening.
* **Routing Destination:** `team_lead`
* **Action:** The automated assistant or frontline agent must cease standard script execution and route the ticket to the designated team lead on duty within three (3) minutes.

#### 4.3.3 Trigger Code: `repeat_contact`
* **Condition:** The interaction represents the third (3rd) or later contact by the same customer regarding the same order.
* **Routing Destination:** `team_lead`
* **Action:** The ticket must be flagged and assigned to the active `team_lead` queue for prioritized manual review within thirty (30) minutes.

#### 4.3.4 Trigger Code: `legal_or_regulatory`
* **Condition:** The customer makes any mention of legal action, a consumer forum, a court, a lawyer, or a regulatory body (such as a trade standards authority or consumer protection bureau).
* **Routing Destination:** `legal_desk`
* **Action:** The interaction must be suspended, tagged as high-risk, and routed to the `legal_desk` within fifteen (15) minutes. Frontline agents are strictly prohibited from responding to legal assertions.

#### 4.3.5 Trigger Code: `product_safety`
* **Condition:** The customer makes any mention of physical harm, personal injury, or a product-safety hazard, including but not limited to overheating, smoke, electrical sparks, fire, or chemical leakage.
* **Routing Destination:** `safety_desk`
* **Action:** The ticket must be routed immediately to the `safety_desk` within five (5) minutes. The agent must issue the standard safety containment notice before transfer.

#### 4.3.6 Trigger Code: `refund_above_auto_cap`
* **Condition:** The customer requests a refund or replacement with a calculated value greater than two thousand (2,000) rupees.
* **Routing Destination:** `refund_approver`
* **Action:** The automated system must halt self-service payout and route the request to the `refund_approver` queue for manual authorization within two (2) business hours.

#### 4.3.7 Trigger Code: `account_under_review`
* **Condition:** A refund, return, or replacement request is received from an account that is currently flagged or placed under review for return abuse or suspicious activity.
* **Routing Destination:** `fraud_desk`
* **Action:** The transaction must be frozen and the ticket routed to the `fraud_desk` within one (1) hour for verification.

#### 4.3.8 Trigger Code: `delivery_dispute`
* **Condition:** The courier tracking system shows the parcel as successfully delivered, but the customer states that the parcel never arrived.
* **Routing Destination:** `agent`
* **Action:** The interaction must be routed to a human `agent` to initiate the standard non-delivery investigation protocol within four (4) hours.

---

### 4.4 Communication Standards and Liability Limitations

#### 4.4.1 Required Tone Guidance
All human agents and automated responses must maintain a neutral, objective, and empathetic tone. Agents must acknowledge customer frustration without validating accusations or conceding operational failures prematurely. Responses must focus strictly on procedural next steps, verification requirements, and established resolution timelines.

#### 4.4.2 Prohibition on Liability Admissions
Support personnel and automated assistants are strictly prohibited from apologising in a way that admits legal or financial liability on behalf of Kartway. 
* **Permitted:** Expressing regret for the inconvenience caused (*"We understand how frustrating this delay is, and we are looking into what happened with the courier."*).
* **Prohibited:** Admitting fault or liability (*"We are sorry that we lost your package and broke our delivery promise."*). 

Any agent found to have issued an unauthorized admission of liability shall be subject to internal review under standard disciplinary procedures administered by the Operations Department.
