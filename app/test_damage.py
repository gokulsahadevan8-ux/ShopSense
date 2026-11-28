
from app.order_tools import check_refund_eligibility

result = check_refund_eligibility(
    order_ref="KW-O-000000",
    reason_code="damaged"
)

print(result)
