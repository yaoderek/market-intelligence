from mi_platform.models import (
    Action,
    CandidateIdea,
    CandidateOrigin,
    Holding,
    Recommendation,
)


def test_holding_normalizes_ticker_and_tags() -> None:
    holding = Holding(
        ticker=" nvda ",
        company_name="Nvidia",
        asset_type="stock",
        shares=4.5,
        current_value=866.38,
        portfolio_weight=5.42,
        avg_cost=150.04,
        unrealized_gain_loss=191.20,
        tags=["AI", " Semis "],
        thesis_notes="",
        data_source="screenshot",
    )

    assert holding.ticker == "NVDA"
    assert holding.tags == ["ai", "semis"]


def test_recommendation_requires_supported_action() -> None:
    recommendation = Recommendation(
        ticker="NVDA",
        action=Action.ADD,
        conviction=82,
        current_weight=5.42,
        target_weight=8.0,
        suggested_dollar_move=650.0,
        staged_entry_plan="Buy half now and half after earnings volatility settles.",
        main_reason="High-quality AI infrastructure compounder.",
        main_risk="Valuation leaves little room for execution errors.",
        catalyst_window="3-12 months",
        source_item_ids=["source-1"],
        committee_review_id="review-1",
    )

    assert recommendation.action is Action.ADD
    assert recommendation.conviction == 82


def test_candidate_origin_is_explicit() -> None:
    candidate = CandidateIdea(
        id="NVDA",
        ticker="NVDA",
        company_name="Nvidia",
        origin=CandidateOrigin.PORTFOLIO,
        themes=["ai", "semis"],
        related_holdings=[],
        source_item_ids=[],
        freshness_score=50,
        initial_score=60,
        status="active",
    )

    assert candidate.origin is CandidateOrigin.PORTFOLIO
