# Shipping, Delivery and Lost-Parcel Policy

# Kartway Customer Operations Policy Handbook
## Section 8: Shipping, Transit, and Delivery Policy
**Document Reference:** KOP-LOG-804  
**Effective Date:** 14 January 2026  
**Applies To:** All Tier-1 and Tier-2 Customer Operations Agents, Escalations Team, Logistics Operations

---

### 8.1 Delivery Service Level Agreements (SLAs)

8.1.1 The delivery promise for any order is calculated from the exact calendar date the order is placed (`order date`). The applicable service tier and geographic classification determine the delivery deadline.

8.1.2 Geographic classification (Metro versus Non-Metro) is hardcoded into the Kartway shipping engine based on the recipient's postal code prefix. Agents must not manually override classification.

8.1.3 The standard delivery SLAs by service tier and geography are defined as follows:
1. **Express / Metro Address:** 2 days from order date.
2. **Express / Non-Metro Address:** 3 days from order date.
3. **Standard / Metro Address:** 5 days from order date.
4. **Standard / Non-Metro Address:** 7 days from order date.
5. **Economy / Metro Address:** 10 days from order date.
6. **Economy / Non-Metro Address:** 10 days from order date.

---

### 8.2 Definition of Delayed Shipments and Compensation Ladder

8.2.1 A shipment is officially defined as **delayed** when it is delivered to the customer after the promised delivery date calculated under Clause 8.1.3.

8.2.2 If a delayed shipment is kept by the customer, compensation must be issued as a goodwill credit directly to the customer's Kartway wallet. Cash refunds are not permitted for delayed-in-transit orders that are ultimately delivered and retained.

8.2.3 The compensation ladder for delayed orders is strictly governed by the number of calendar days elapsed between the promised delivery date and the actual delivery date scan:
1. **1 to 2 days late:** Standard operational apology issued via email or chat template; no monetary credit is authorised.
2. **3 to 5 days late:** A 100 rupee credit applied to the Kartway wallet.
3. **6 or more days late:** A 250 rupee credit applied to the Kartway wallet.

8.2.4 Wallet credits under Clause 8.2.3 must be manually triggered by the agent via the billing management tab using macro `LOG-DELAY-CREDIT`.

---

### 8.3 Lost-in-Transit Declarations

8.3.1 A shipped order that remains undelivered exactly **10 days** after its promised delivery date must be formally declared as **lost in transit** by the system or the assigned support agent.

8.3.2 Upon a lost-in-transit declaration, the customer is entitled to choose between:
1. A full refund to the original payment method, or
2. A free replacement order of identical items.

8.3.3 The financial transaction for the refund or replacement must be authorised according to the standard delegation of authority tiers based on the total order value. Agents exceeding their specific monetary approval limit must route the replacement or refund through the Logistics Escalations Queue managed by Team Lead Rajeshwar Nair.

---

### 8.4 Disputed Delivery Scans ("Delivered Not Received")

8.4.1 When a courier tracking system marks a shipment as "delivered" but the customer disputes receipt, the customer must report the discrepancy to Kartway support within **3 days** of the timestamped delivery scan. Reports received after 3 days will be rejected under delivery dispute policy limits.

8.4.2 Automated assistants (chatbots) are strictly prohibited from resolving delivery disputes on their own. The automated system must immediately route any "delivered not received" query to a human agent.

8.4.3 Upon receiving a valid report within the 3-day window, a human agent must open a formal carrier investigation claim. 

8.4.4 The investigation concludes within **5 business days** of opening. Agents must not issue refunds or replacements before the carrier investigation concludes, except where authorized by Section 8.3.

8.4.5 Carrier partners have designated Service Level Agreements to answer and resolve claims submitted by Kartway agents. The mandatory business day response windows by carrier are:
1. **Bluedart:** 2 business days.
2. **Delhivery:** 3 business days.
3. **Ecom Express:** 3 business days.
4. **IndiaPost:** 5 business days.
5. **XpressBees:** 4 business days.

---

### 8.5 Address-Change Cutoffs

8.5.1 The delivery address for an order can be changed **only** while the internal order status is marked as `placed`. 

8.5.2 Once an order progresses past the `placed` status (such as `manifested`, `picked`, or `shipped`), no agent, supervisor, or automated system is permitted to alter the delivery address. Customers requesting address modifications after shipment must be advised to coordinate directly with the assigned carrier using the provided waybill number, subject to carrier rules.
