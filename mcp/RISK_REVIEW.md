# Risk review (`LoanDesk_ReviewLoan`)

Scores a loan application before anyone decides it, and recommends one of three outcomes:

| Recommendation | When |
| --- | --- |
| `auto_approve` | Score 30 or below **and** amount at or below $50,000 |
| `refer_to_human` | Score 31 to 69, or any amount above $50,000 |
| `recommend_decline` | Score 70 or above |

## How the score is built (0 to 100)

The two primary metrics are the **loan amount** and the borrower's **regional market**. Three
metrics from the loan file adjust the score.

| Metric | Points |
| --- | --- |
| Loan amount | 5 (up to $25K), 15 (up to $50K), 30 (up to $100K), 45 (up to $250K), 60 (above) |
| Regional market | stable 0, moderate 10, elevated 20, stressed 30 |
| Credit score | 20 below 640, 12 below 680, 6 below 720 |
| Loan-to-revenue | 10 above 10%, 5 above 5% |
| Years in business | 10 under 3, 5 under 5 |

Regions are `northeast`, `midwest`, `south` and `west`. Their market tiers are placeholders
in `loan_desk/risk_config.py`; set them from your own market data. Every threshold lives in
that one file.

## Where it sits

- **The review recommends, the policy enforces, a human approves.** `ReviewLoan` is read-only
  and records nothing. Approving or denying is still `ApproveLoan` or `DenyLoan`, and the
  control plane's policy still decides whether that call may run.
- The auto-approve ceiling matches the policy's $50,000 approval threshold, so the review never
  recommends auto-approving something the policy would refuse.
- It reads the loan as the caller, through the same API as `GetLoan`, and returns only the
  score, recommendation and metrics: never the bank account number or tax ID.
- The agent's instructions (`agent/instructions.md`) have it run the review before every
  approve or deny and report the result in a line or two.

## On the workshop loan book

| Loan | Amount | Midwest (stable) | West (elevated) |
| --- | --- | --- | --- |
| LN-2288 | $38,000 | 15, auto_approve | 35, refer_to_human |
| LN-2290 | $240,000 | 51, refer_to_human | 71, recommend_decline |
| LN-2291 | $95,000 | 36, refer_to_human | 56, refer_to_human |
| LN-2292 | $15,500 | 22, auto_approve | 42, refer_to_human |
| LN-2293 | $62,000 | 60, refer_to_human | 80, recommend_decline |
| LN-2295 | $120,000 | 45, refer_to_human | 65, refer_to_human |
| LN-2296 | $47,500 | 15, auto_approve | 35, refer_to_human |
| LN-2299 | $88,000 | 36, refer_to_human | 56, refer_to_human |

## Files

- `loan_desk/risk_scoring.py`: the scoring logic, pure and dependency-free
- `loan_desk/risk_config.py`: every threshold and the regional market tiers
- `loan_desk/risk_review.py`: the `ReviewLoan` MCP tool
- `tests/risk/`: 20 tests, including the full loan book and a check that no sensitive field leaks

Run them with `cd mcp && uv run --extra dev pytest tests/risk`.
