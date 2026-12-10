"""ReviewLoan: score a loan application's risk before anyone decides it.

Reads the loan through the same API as GetLoan, as the caller, then scores it
with `risk_scoring.review`. It returns only the score, the recommendation and
the metrics behind it, never the borrower's bank account number or tax ID.
It records nothing: approving or denying is still ApproveLoan and DenyLoan,
under the control plane's policy.
"""


from enum import Enum
from typing import Annotated, Any

from arcade_mcp_server import Context

from loan_desk.app import app
from loan_desk.loans import LoanId, _call, _read, _requires_auth, _requires_secrets
from loan_desk.risk_scoring import load_config, review

__all__ = ["MarketRegion", "review_loan"]

MarketRegion = Enum(  # type: ignore[misc]
    "MarketRegion", {name.upper(): name for name in load_config()["regional_markets"]}, type=str
)


@app.tool(requires_auth=_requires_auth, requires_secrets=_requires_secrets, metadata=_read)
async def review_loan(
    context: Context,
    loan_id: LoanId,
    region: Annotated[
        MarketRegion,
        "The US region where the borrower operates, which sets the regional market risk.",
    ],
) -> Annotated[dict[str, Any], "The risk score, the recommendation and the metrics behind it."]:
    """Score a loan application's risk from its amount, the borrower's regional market, credit score, loan-to-revenue and years in business, and recommend auto_approve, refer_to_human or recommend_decline. Records nothing and changes nothing: a recommendation is not a decision, and approving or denying still goes through ApproveLoan or DenyLoan under policy. Returns the 0-100 score, the recommendation, a one-line summary and each metric's points; never the borrower's bank account number or tax ID."""
    loan = await _call(context, "GET", f"/loans/{loan_id}")
    return review(loan, region.value).to_dict()
