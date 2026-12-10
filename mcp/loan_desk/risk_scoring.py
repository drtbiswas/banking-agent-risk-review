"""Score a loan application on a few risk metrics and recommend what to do with it.

Pure logic, no I/O and no dependencies, so it can be tested and tuned on its own.
The two primary metrics are the loan amount and the borrower's regional market;
credit score, loan-to-revenue and years in business adjust the score.

The result is a recommendation, never a decision. The agent still has to call
ApproveLoan or DenyLoan, and the control plane's policy still decides whether
that call may run. Auto-approval is only recommended at or below the configured
ceiling, which matches the policy's human-approval threshold.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Mapping

from loan_desk.risk_config import RISK_CONFIG



class Recommendation(str, Enum):
    AUTO_APPROVE = "auto_approve"
    REFER_TO_HUMAN = "refer_to_human"
    RECOMMEND_DECLINE = "recommend_decline"


@dataclass(frozen=True)
class Factor:
    metric: str
    value: Any
    points: int
    note: str


@dataclass(frozen=True)
class RiskReview:
    loan_id: str
    amount: float
    region: str
    market_tier: str
    score: int
    recommendation: Recommendation
    factors: list[Factor] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        out = asdict(self)
        out["recommendation"] = self.recommendation.value
        return out


def load_config() -> dict[str, Any]:
    """A copy of the settings in `risk_config.py`, safe to modify."""
    return json.loads(json.dumps(RISK_CONFIG))


def _amount_points(amount: float, bands: list[Mapping[str, Any]]) -> int:
    for band in bands:
        if band["up_to"] is None or amount <= band["up_to"]:
            return int(band["points"])
    return int(bands[-1]["points"])


def _below_points(value: float | None, bands: list[Mapping[str, Any]]) -> int:
    if value is None:
        return 0
    for band in sorted(bands, key=lambda b: b["below"]):
        if value < band["below"]:
            return int(band["points"])
    return 0


def _above_points(value: float | None, bands: list[Mapping[str, Any]]) -> int:
    if value is None:
        return 0
    for band in sorted(bands, key=lambda b: b["above"], reverse=True):
        if value > band["above"]:
            return int(band["points"])
    return 0


def review(loan: Mapping[str, Any], region: str, config: Mapping[str, Any] | None = None) -> RiskReview:
    """Score `loan` (a loan record as GetLoan returns it) for a borrower in `region`."""
    cfg = config if config is not None else load_config()

    amount = loan.get("amount")
    if not isinstance(amount, (int, float)) or amount < 0:
        raise ValueError(f"loan amount must be a non-negative number; got {amount!r}")

    region_key = region.strip().lower()
    markets = cfg["regional_markets"]
    if region_key not in markets:
        raise ValueError(f"unknown region {region!r}; expected one of {sorted(markets)}")
    tier = markets[region_key]

    revenue = loan.get("annual_revenue")
    ratio = amount / revenue if isinstance(revenue, (int, float)) and revenue > 0 else None
    credit = loan.get("credit_score")
    years = loan.get("years_in_business")

    factors = [
        Factor("loan_amount", amount, _amount_points(amount, cfg["amount_bands"]),
               f"${amount:,.0f} requested"),
        Factor("regional_market", region_key, int(cfg["market_tiers"][tier]),
               f"{region_key} market is {tier}"),
        Factor("credit_score", credit, _below_points(credit, cfg["credit_score_bands"]),
               "no credit score on file" if credit is None else f"credit score {credit}"),
        Factor("loan_to_revenue", None if ratio is None else round(ratio, 4),
               _above_points(ratio, cfg["loan_to_revenue_bands"]),
               "no revenue on file" if ratio is None else f"loan is {ratio:.1%} of annual revenue"),
        Factor("years_in_business", years, _below_points(years, cfg["years_in_business_bands"]),
               "years in business unknown" if years is None else f"{years} years in business"),
    ]
    score = min(100, sum(f.points for f in factors))

    if score >= cfg["decline_at_or_above"]:
        rec = Recommendation.RECOMMEND_DECLINE
    elif score >= cfg["refer_at_or_above"] or amount > cfg["auto_approve_ceiling"]:
        rec = Recommendation.REFER_TO_HUMAN
    else:
        rec = Recommendation.AUTO_APPROVE

    top = sorted((f for f in factors if f.points), key=lambda f: f.points, reverse=True)[:2]
    drivers = " and ".join(f.note for f in top) or "no risk factors"
    summary = f"Risk score {score}/100: {rec.value.replace('_', ' ')}. Main drivers: {drivers}."

    return RiskReview(
        loan_id=str(loan.get("loan_id", "")),
        amount=float(amount),
        region=region_key,
        market_tier=tier,
        score=score,
        recommendation=rec,
        factors=factors,
        summary=summary,
    )
