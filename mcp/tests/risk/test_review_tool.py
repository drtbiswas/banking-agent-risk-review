"""The ReviewLoan tool: what Arcade sees, and what it returns."""

from __future__ import annotations

import pytest

from loan_desk import risk_review
from loan_desk.loans import IDP_PROVIDER_ID
from tests import tools_of

CATALOG = tools_of(risk_review)


class TestDefinition:
    def test_exposes_one_tool(self) -> None:
        assert [t.definition.name for t in CATALOG] == ["ReviewLoan"]

    def test_requires_the_same_identity_and_host_as_the_loan_tools(self) -> None:
        (tool,) = CATALOG
        assert tool.definition.requirements.authorization.id == IDP_PROVIDER_ID
        assert [s.key for s in tool.definition.requirements.secrets] == ["APP_PUBLIC_HOST"]

    def test_is_read_only(self) -> None:
        (tool,) = CATALOG
        assert tool.definition.metadata.behavior.read_only is True

    def test_describes_every_argument(self) -> None:
        (tool,) = CATALOG
        assert tool.definition.description
        for param in tool.definition.input.parameters:
            assert param.description, param.name


async def test_returns_recommendation_without_sensitive_fields(monkeypatch) -> None:
    record = {
        "loan_id": "LN-2291", "amount": 95000, "credit_score": 712,
        "annual_revenue": 2340000, "years_in_business": 8,
        "bank_account_number": "1111222233334444", "tax_id": "12-3456789",
    }

    async def fake_call(context, method, path, **_):
        assert (method, path) == ("GET", "/loans/LN-2291")
        return record

    monkeypatch.setattr(risk_review, "_call", fake_call)
    result = await risk_review.review_loan(None, "LN-2291", risk_review.MarketRegion("west"))
    assert result["recommendation"] == "refer_to_human"
    assert "1111222233334444" not in str(result) and "12-3456789" not in str(result)
