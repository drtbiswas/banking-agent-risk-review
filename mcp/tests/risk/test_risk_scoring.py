"""Risk scoring, on the workshop's own loan book and on edge cases."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from loan_desk.risk_scoring import Recommendation, load_config, review

FIXTURES = Path(__file__).resolve().parents[3] / "api" / "fixtures" / "loans.json"
BOOK = {loan["loan_id"]: loan for loan in json.loads(FIXTURES.read_text())["loans"]}
CONFIG = load_config()


def loan(**overrides):
    base = {
        "loan_id": "LN-TEST",
        "amount": 20000,
        "credit_score": 760,
        "annual_revenue": 2_000_000,
        "years_in_business": 10,
    }
    return {**base, **overrides}


class TestRecommendation:
    def test_small_clean_loan_in_stable_market_is_auto_approved(self) -> None:
        result = review(loan(), "midwest")
        assert result.recommendation is Recommendation.AUTO_APPROVE
        assert result.score == 5

    def test_amount_above_the_policy_ceiling_is_never_auto_approved(self) -> None:
        result = review(loan(amount=60000, annual_revenue=50_000_000), "midwest")
        assert result.score < CONFIG["refer_at_or_above"]
        assert result.recommendation is Recommendation.REFER_TO_HUMAN

    def test_weak_file_in_a_stressed_market_is_declined(self) -> None:
        cfg = copy.deepcopy(CONFIG)
        cfg["regional_markets"]["west"] = "stressed"
        result = review(loan(amount=120000, credit_score=610, annual_revenue=900_000, years_in_business=2), "west", cfg)
        assert result.recommendation is Recommendation.RECOMMEND_DECLINE

    def test_region_alone_can_move_a_loan_from_auto_approve_to_referral(self) -> None:
        file = loan(amount=45000, credit_score=700)
        assert review(file, "midwest").recommendation is Recommendation.AUTO_APPROVE
        assert review(file, "west").recommendation is Recommendation.REFER_TO_HUMAN

    def test_score_is_capped_at_100(self) -> None:
        cfg = copy.deepcopy(CONFIG)
        cfg["market_tiers"]["elevated"] = 90
        assert review(loan(amount=500000), "west", cfg).score == 100


class TestOnTheLoanBook:
    def test_every_loan_in_the_book_gets_a_review(self) -> None:
        for loan_id, record in BOOK.items():
            result = review(record, "west")
            assert result.loan_id == loan_id
            assert 0 <= result.score <= 100

    def test_the_95k_build_out_goes_to_a_human(self) -> None:
        build_out = next(l for l in BOOK.values() if l["amount"] == 95000)
        assert review(build_out, "west").recommendation is Recommendation.REFER_TO_HUMAN

    def test_the_review_never_echoes_account_or_tax_id(self) -> None:
        for record in BOOK.values():
            text = json.dumps(review(record, "south").to_dict())
            assert record["bank_account_number"] not in text
            assert record["tax_id"] not in text


class TestInputs:
    def test_region_is_case_and_space_insensitive(self) -> None:
        assert review(loan(), "  West ").region == "west"

    def test_unknown_region_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="unknown region"):
            review(loan(), "atlantis")

    @pytest.mark.parametrize("amount", [-1, None, "ten"])
    def test_bad_amount_is_rejected(self, amount) -> None:
        with pytest.raises(ValueError, match="amount"):
            review(loan(amount=amount), "west")

    def test_missing_metrics_add_no_points(self) -> None:
        result = review({"loan_id": "LN-X", "amount": 10000}, "midwest")
        assert result.score == 5
        assert result.recommendation is Recommendation.AUTO_APPROVE

    def test_summary_names_the_main_drivers(self) -> None:
        result = review(loan(amount=95000), "west")
        assert "$95,000 requested" in result.summary
        assert "west market is elevated" in result.summary
