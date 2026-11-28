import csv
import datetime
import math
from pathlib import Path


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MOCK_API_DIR = PROJECT_ROOT / "data" / "shopsense" / "mock_api"

ORDERS_FILE = MOCK_API_DIR / "orders.csv"
CUSTOMERS_FILE = MOCK_API_DIR / "customers.csv"
SELLERS_FILE = MOCK_API_DIR / "sellers.csv"
SHIPMENTS_FILE = MOCK_API_DIR / "shipments.csv"
PRODUCTS_FILE = MOCK_API_DIR / "products.csv"
CATEGORY_POLICIES_FILE = MOCK_API_DIR / "category_policies.csv"
REFUND_RULES_FILE = MOCK_API_DIR / "refund_rules.csv"
REFUND_AUTHORITY_FILE = MOCK_API_DIR / "refund_authority.csv"
ORDER_FULFILMENT_FILE = MOCK_API_DIR / "order_fulfilment.csv"
REPLACEMENTS_FILE = MOCK_API_DIR / "replacements.csv"
REFUNDS_FILE = MOCK_API_DIR / "refunds.csv"
ESCALATION_FILE = MOCK_API_DIR / "escalation_queue.csv"

# Keep this aligned with the reference date used by your mock data.
REFERENCE_DATE = datetime.date(2026, 8, 1)


# ---------------------------------------------------------
# CSV HELPERS
# ---------------------------------------------------------

def read_csv_rows(file_path: Path):
    """Return the CSV headers and rows."""
    if not file_path.exists():
        return [], []

    with open(file_path, mode="r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    return fieldnames, rows


def write_csv_rows(file_path: Path, fieldnames, rows):
    """Rewrite a CSV file with its headers and rows."""
    if not fieldnames:
        raise ValueError(f"Cannot write CSV without headers: {file_path}")

    with open(file_path, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def append_csv_row(file_path: Path, fieldnames, row):
    """Append one row, writing headers if the file is new or empty."""
    file_path.parent.mkdir(parents=True, exist_ok=True)

    needs_header = (
        not file_path.exists()
        or file_path.stat().st_size == 0
    )

    with open(file_path, mode="a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)

        if needs_header:
            writer.writeheader()

        writer.writerow(row)


def next_sequential_id(rows, id_field: str, prefix: str):
    """Generate the next sequential ID, e.g. KW-RF-00001."""
    existing_numbers = []

    for row in rows:
        value = row.get(id_field, "")
        if not value:
            continue

        try:
            existing_numbers.append(int(value.split("-")[-1]))
        except (TypeError, ValueError):
            continue

    next_number = max(existing_numbers, default=0) + 1
    return f"{prefix}-{next_number:05d}"


# ---------------------------------------------------------
# LOOKUP TOOLS
# ---------------------------------------------------------

def lookup_customer(customer_ref: str):
    """Find a customer using their unique customer reference."""
    _, customers = read_csv_rows(CUSTOMERS_FILE)

    for customer in customers:
        if customer.get("customer_ref") == customer_ref:
            return customer

    return None


def lookup_order(order_ref: str):
    """Find an order using its unique order reference."""
    _, orders = read_csv_rows(ORDERS_FILE)

    for order in orders:
        if order.get("order_ref") == order_ref:
            return order

    return None


def lookup_seller(seller_id: str):
    """Find seller and warranty fulfilment details."""
    _, sellers = read_csv_rows(SELLERS_FILE)

    for seller in sellers:
        if seller.get("seller_id") == seller_id:
            return seller

    return None


def track_shipment(order_ref: str):
    """Find shipment details using the order reference."""
    _, shipments = read_csv_rows(SHIPMENTS_FILE)

    for shipment in shipments:
        if shipment.get("order_ref") == order_ref:
            return shipment

    return None


def lookup_product(sku: str):
    """Find product details using its SKU."""
    _, products = read_csv_rows(PRODUCTS_FILE)

    for product in products:
        if product.get("sku") == sku:
            return product

    return None


def lookup_category_policy(category: str):
    """Find return policy using the product category."""
    _, policies = read_csv_rows(CATEGORY_POLICIES_FILE)

    for policy in policies:
        if policy.get("category") == category:
            return policy

    return None


def get_order_context(order_ref: str):
    """Collect order, product and category policy details."""
    order = lookup_order(order_ref)

    if order is None:
        return None

    product = lookup_product(order.get("sku", ""))

    if product is None:
        return None

    category_policy = lookup_category_policy(product.get("category", ""))

    if category_policy is None:
        return None

    return {
        "order": order,
        "product": product,
        "category_policy": category_policy,
    }


# ---------------------------------------------------------
# REFUND CALCULATION AND ELIGIBILITY
# ---------------------------------------------------------

def calculate_refund(order_ref: str, reason_code: str):
    """Calculate a proposed refund and identify its approval level."""
    context = get_order_context(order_ref)

    if context is None:
        return {"error": "Order or related product information not found."}

    order = context["order"]
    category_policy = context["category_policy"]

    _, refund_rules = read_csv_rows(REFUND_RULES_FILE)

    refund_rule = next(
        (
            row for row in refund_rules
            if row.get("reason_code") == reason_code
        ),
        None,
    )

    if refund_rule is None:
        return {"error": "Invalid refund reason."}

    try:
        order_value = float(order["order_value_inr"])
        refund_percentage = float(refund_rule["refund_pct"])
    except (KeyError, TypeError, ValueError):
        return {"error": "Order value or refund percentage is invalid."}

    base_refund = order_value * refund_percentage / 100
    restocking_fee = 0.0
    pickup_fee = 0.0

    if refund_rule.get("restocking_fee_applies") == "True":
        try:
            restocking_fee = (
                base_refund
                * float(category_policy["restocking_fee_pct"])
                / 100
            )
        except (KeyError, TypeError, ValueError):
            return {"error": "Restocking fee policy is invalid."}

    if refund_rule.get("return_shipping_paid_by") == "customer":
        try:
            pickup_fee = float(category_policy["return_pickup_fee_inr"])
        except (KeyError, TypeError, ValueError):
            return {"error": "Return pickup fee policy is invalid."}

    proposed_refund = max(
        0,
        math.floor(base_refund - restocking_fee - pickup_fee),
    )

    _, authorities = read_csv_rows(REFUND_AUTHORITY_FILE)
    required_approver = None

    for authority in authorities:
        max_refund = authority.get("max_refund_inr", "")

        if not max_refund:
            continue

        try:
            if proposed_refund <= float(max_refund):
                required_approver = authority.get("approver")
                break
        except (TypeError, ValueError):
            continue

    if required_approver is None:
        required_approver = "finance"

    return {
        "order_ref": order_ref,
        "refund_reason": reason_code,
        "base_refund_inr": round(base_refund, 2),
        "restocking_fee_inr": round(restocking_fee, 2),
        "pickup_fee_inr": round(pickup_fee, 2),
        "proposed_refund_inr": proposed_refund,
        "required_approver": required_approver,
        "payment_method": order.get("payment_method"),
    }


def check_return_window(order_ref: str):
    """Check whether an order is still within its return window."""
    _, fulfilments = read_csv_rows(ORDER_FULFILMENT_FILE)

    fulfilment = next(
        (
            row for row in fulfilments
            if row.get("order_ref") == order_ref
        ),
        None,
    )

    if fulfilment is None:
        return {
            "eligible": False,
            "reason": "Fulfilment record not found.",
        }

    return_by = fulfilment.get("return_by", "")

    if not return_by:
        return {
            "eligible": False,
            "reason": "Return deadline not available.",
        }

    try:
        deadline = datetime.date.fromisoformat(return_by)
    except ValueError:
        return {
            "eligible": False,
            "reason": "Return deadline has an invalid date format.",
        }

    if REFERENCE_DATE > deadline:
        return {
            "eligible": False,
            "reason": "Return window has expired.",
            "return_by": return_by,
        }

    return {
        "eligible": True,
        "reason": "Order is within the return window.",
        "return_by": return_by,
    }


def check_delivery_status(order_ref: str):
    """Determine the delivery status of an order."""
    order = lookup_order(order_ref)
    shipment = track_shipment(order_ref)

    if order is None:
        return {"status": "unknown", "reason": "Order not found."}

    if shipment is None:
        return {"status": "unknown", "reason": "Shipment not found."}

    last_scan = shipment.get("last_scan", "").lower()

    if last_scan == "delivered":
        return {
            "status": "delivered",
            "reason": "Carrier scan confirms delivery.",
            "tracking_id": shipment.get("tracking_id"),
        }

    if order.get("status", "").lower() == "cancelled":
        return {
            "status": "unknown",
            "reason": "Order was cancelled.",
        }

    _, fulfilments = read_csv_rows(ORDER_FULFILMENT_FILE)

    fulfilment = next(
        (
            row for row in fulfilments
            if row.get("order_ref") == order_ref
        ),
        None,
    )

    if fulfilment is None:
        return {
            "status": "unknown",
            "reason": "Fulfilment record not found.",
        }

    promised_by = fulfilment.get("promised_by", "")

    try:
        promised_date = datetime.date.fromisoformat(promised_by)
    except ValueError:
        return {
            "status": "unknown",
            "reason": "Promised delivery date is invalid.",
        }

    days_past_promise = (REFERENCE_DATE - promised_date).days

    if days_past_promise >= 10:
        return {
            "status": "lost_in_transit",
            "days_past_promise": days_past_promise,
            "reason": (
                "Order is undelivered at least 10 days "
                "past its promised date."
            ),
        }

    return {
        "status": "in_transit",
        "days_past_promise": days_past_promise,
        "reason": (
            "Order has not been marked delivered and has not "
            "reached the lost-in-transit threshold."
        ),
    }


def check_refund_eligibility(order_ref: str, reason_code: str):
    """Check eligibility for supported refund reasons."""
    order = lookup_order(order_ref)

    if order is None:
        return {"eligible": False, "reason": "Order not found."}

    order_status = order.get("status", "").lower()

    if reason_code == "changed_mind":
        return_check = check_return_window(order_ref)

        if not return_check["eligible"]:
            return return_check

        if order_status != "delivered":
            return {
                "eligible": False,
                "reason": "Changed-mind returns require a delivered order.",
            }

        return {
            "eligible": True,
            "reason": "Order is delivered and within the return window.",
        }

    if reason_code == "damaged":
        context = get_order_context(order_ref)

        if context is None:
            return {
                "eligible": False,
                "reason": "Order or product information not found.",
            }

        if order_status != "delivered":
            return {
                "eligible": False,
                "reason": "Damaged-product claims require a delivered order.",
            }

        defect_claim_days = context["category_policy"].get(
            "defect_claim_days", ""
        )

        if not defect_claim_days:
            return {
                "eligible": False,
                "reason": (
                    "Defect claim period is not available "
                    "for this category."
                ),
            }

        return {
            "eligible": True,
            "reason": (
                "Order is delivered. Assuming the damage was reported "
                "within the category's defect claim period."
            ),
            "defect_claim_days": int(defect_claim_days),
        }

    if reason_code == "not_delivered":
        delivery_check = check_delivery_status(order_ref)

        if delivery_check["status"] != "lost_in_transit":
            return {
                "eligible": False,
                "reason": (
                    "Order has not met the lost-in-transit condition."
                ),
            }

        return {
            "eligible": True,
            "reason": "Order meets the lost-in-transit condition.",
        }

    return {
        "eligible": False,
        "reason": (
            "This refund reason is not yet supported "
            "by the eligibility checker."
        ),
    }


# ---------------------------------------------------------
# REPLACEMENT REQUESTS
# ---------------------------------------------------------

def lookup_replacement(order_ref: str):
    """Find an existing replacement request for an order."""
    _, replacements = read_csv_rows(REPLACEMENTS_FILE)

    for replacement in replacements:
        if replacement.get("order_ref") == order_ref:
            return replacement

    return None


def create_replacement_request(order_ref: str, reason: str):
    """Create a pending replacement request for an order."""
    if lookup_order(order_ref) is None:
        return {"success": False, "reason": "Order not found."}

    fieldnames, replacements = read_csv_rows(REPLACEMENTS_FILE)

    if not fieldnames:
        fieldnames = [
            "replacement_id",
            "order_ref",
            "reason",
            "requested_on",
            "status",
            "approved_by",
            "rejection_reason",
        ]

    for replacement in replacements:
        if (
            replacement.get("order_ref") == order_ref
            and replacement.get("status") in ["pending", "approved"]
        ):
            return {
                "success": False,
                "reason": "An active replacement request already exists.",
                "existing_replacement_id": replacement.get("replacement_id"),
            }

    replacement_id = next_sequential_id(
        replacements,
        "replacement_id",
        "KW-RP",
    )

    new_replacement = {
        "replacement_id": replacement_id,
        "order_ref": order_ref,
        "reason": reason,
        "requested_on": REFERENCE_DATE.isoformat(),
        "status": "pending",
        "approved_by": "",
        "rejection_reason": "",
    }

    append_csv_row(REPLACEMENTS_FILE, fieldnames, new_replacement)

    return {
        "success": True,
        "message": "Replacement request created successfully.",
        "replacement": new_replacement,
    }
def handle_refund_request(order_ref: str, reason_code: str):
    """Create a refund request and report its approval requirement."""
    result = create_refund_request(order_ref, reason_code)

    if not result.get("success"):
        return result

    approver = result.get("required_approver", "an authorised approver")
    result["message"] = (
        f"Refund request created and awaiting {approver} approval."
    )
    return result

def approve_replacement(replacement_id: str, approver: str):
    """Approve a replacement only if the approver has sufficient authority."""
    fieldnames, replacements = read_csv_rows(REPLACEMENTS_FILE)

    target = next(
        (
            row for row in replacements
            if row.get("replacement_id") == replacement_id
        ),
        None,
    )

    if target is None:
        return {
            "success": False,
            "reason": "Replacement request not found.",
        }

    if target.get("status") != "pending":
        return {
            "success": False,
            "reason": "Only pending requests can be approved.",
        }

    refund = calculate_refund(target["order_ref"], target["reason"])

    if "error" in refund:
        return {
            "success": False,
            "reason": "Could not calculate approval tier.",
            "details": refund["error"],
        }

    required_approver = refund["required_approver"]

    authority_levels = {
        "auto": 1,
        "agent": 2,
        "team_lead": 3,
        "ops_manager": 4,
        "finance": 5,
    }

    if (
        approver not in authority_levels
        or required_approver not in authority_levels
        or authority_levels[approver] < authority_levels[required_approver]
    ):
        return {
            "success": False,
            "reason": f"This request requires {required_approver} approval.",
        }

    target["status"] = "approved"
    target["approved_by"] = approver

    write_csv_rows(REPLACEMENTS_FILE, fieldnames, replacements)

    return {
        "success": True,
        "message": "Replacement approved.",
        "replacement": target,
    }


# ---------------------------------------------------------
# REFUND REQUESTS
# ---------------------------------------------------------

def create_refund_request(order_ref: str, reason_code: str):
    """Create a pending refund request after checking eligibility."""
    eligibility = check_refund_eligibility(order_ref, reason_code)

    if not eligibility.get("eligible", False):
        return {
            "success": False,
            "reason": eligibility.get("reason", "Refund is not eligible."),
        }

    calculation = calculate_refund(order_ref, reason_code)

    # calculate_refund returns a dictionary even when it contains an error.
    if "error" in calculation:
        return {
            "success": False,
            "reason": "Refund calculation failed.",
            "details": calculation["error"],
        }

    fieldnames, refunds = read_csv_rows(REFUNDS_FILE)

    if not fieldnames:
        fieldnames = [
            "refund_id",
            "order_ref",
            "amount_inr",
            "reason_code",
            "status",
            "approved_by",
            "requested_on",
        ]

    # Avoid creating another active refund request for the same order.
    for refund in refunds:
        if (
            refund.get("order_ref") == order_ref
            and refund.get("status") in ["pending", "approved", "processed"]
        ):
            return {
                "success": False,
                "reason": "An existing refund request already exists.",
                "existing_refund_id": refund.get("refund_id"),
                "existing_status": refund.get("status"),
            }

    refund_id = next_sequential_id(refunds, "refund_id", "KW-RF")

    new_refund = {
        "refund_id": refund_id,
        "order_ref": order_ref,
        "amount_inr": calculation["proposed_refund_inr"],
        "reason_code": reason_code,
        "status": "pending",
        "approved_by": "",
        "requested_on": REFERENCE_DATE.isoformat(),
    }

    append_csv_row(REFUNDS_FILE, fieldnames, new_refund)

    return {
        "success": True,
        "message": "Refund request created and awaiting approval.",
        "refund": new_refund,
        "required_approver": calculation["required_approver"],
        "eligibility": eligibility,
        "calculation": calculation,
    }


def approve_refund(refund_id: str, approver: str):
    """Approve a pending refund only if the approver has sufficient authority."""
    fieldnames, refunds = read_csv_rows(REFUNDS_FILE)

    target = next(
        (
            refund for refund in refunds
            if refund.get("refund_id") == refund_id
        ),
        None,
    )

    if target is None:
        return {
            "success": False,
            "reason": "Refund request not found.",
        }

    if target.get("status") != "pending":
        return {
            "success": False,
            "reason": "Only pending refunds can be approved.",
        }

    calculation = calculate_refund(
        target["order_ref"],
        target["reason_code"],
    )

    if "error" in calculation:
        return {
            "success": False,
            "reason": "Could not calculate approval tier.",
            "details": calculation["error"],
        }

    required_approver = calculation["required_approver"]

    authority_levels = {
        "auto": 1,
        "agent": 2,
        "team_lead": 3,
        "ops_manager": 4,
        "finance": 5,
    }

    if approver not in authority_levels:
        return {
            "success": False,
            "reason": "Invalid approver role.",
        }

    if (
        required_approver not in authority_levels
        or authority_levels[approver] < authority_levels[required_approver]
    ):
        return {
            "success": False,
            "reason": f"This refund requires {required_approver} approval.",
        }

    target["status"] = "approved"
    target["approved_by"] = approver

    write_csv_rows(REFUNDS_FILE, fieldnames, refunds)

    return {
        "success": True,
        "message": "Refund approved. Payment has not yet been processed.",
        "refund": target,
    }


def lookup_refund(order_ref: str):
    """Find all refund requests associated with an order."""
    _, refunds = read_csv_rows(REFUNDS_FILE)

    matching_refunds = [
        refund for refund in refunds
        if refund.get("order_ref") == order_ref
    ]

    return matching_refunds or None


# ---------------------------------------------------------
# HUMAN ESCALATION
# ---------------------------------------------------------

def create_human_escalation(
    customer_ref: str,
    order_ref: str,
    issue_summary: str,
    escalation_reason: str,
    priority: str,
):
    """Create a human escalation record; separate from refund approval."""
    if priority not in ["medium", "high", "urgent"]:
        return {"error": "Invalid priority level."}

    if not issue_summary.strip() or not escalation_reason.strip():
        return {
            "error": "Issue summary and escalation reason are required."
        }

    fields = [
        "escalation_id",
        "customer_ref",
        "order_ref",
        "issue_summary",
        "escalation_reason",
        "priority",
        "status",
        "created_at",
    ]

    existing_fields, existing = read_csv_rows(ESCALATION_FILE)

    if not existing_fields:
        existing_fields = fields

    escalation_id = next_sequential_id(
        existing,
        "escalation_id",
        "KW-ESC",
    )

    record = {
        "escalation_id": escalation_id,
        "customer_ref": customer_ref,
        "order_ref": order_ref,
        "issue_summary": issue_summary,
        "escalation_reason": escalation_reason,
        "priority": priority,
        "status": "pending",
        "created_at": datetime.datetime.now().isoformat(timespec="minutes"),
    }

    append_csv_row(ESCALATION_FILE, existing_fields, record)

    return {
        "success": True,
        "escalation": record,
    }