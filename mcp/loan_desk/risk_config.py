"""Risk-review settings. Edit these to tune ReviewLoan; points add up to a 0-100 score.

The regional market tiers are placeholders: set them from your own market data.
The auto-approve ceiling matches the policy's human-approval threshold ($50,000),
so the review never recommends auto-approving what the policy would refuse.
"""

RISK_CONFIG = {
    "auto_approve_ceiling": 50000,
    "refer_at_or_above": 31,
    "decline_at_or_above": 70,
    "amount_bands": [
        {"up_to": 25000, "points": 5},
        {"up_to": 50000, "points": 15},
        {"up_to": 100000, "points": 30},
        {"up_to": 250000, "points": 45},
        {"up_to": None, "points": 60},
    ],
    "market_tiers": {"stable": 0, "moderate": 10, "elevated": 20, "stressed": 30},
    "regional_markets": {
        "northeast": "moderate",
        "midwest": "stable",
        "south": "moderate",
        "west": "elevated",
    },
    "credit_score_bands": [
        {"below": 640, "points": 20},
        {"below": 680, "points": 12},
        {"below": 720, "points": 6},
    ],
    "loan_to_revenue_bands": [
        {"above": 0.10, "points": 10},
        {"above": 0.05, "points": 5},
    ],
    "years_in_business_bands": [
        {"below": 3, "points": 10},
        {"below": 5, "points": 5},
    ],
}
