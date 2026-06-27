from mi_platform.models import (
    Action,
    CandidateIdea,
    CandidateOrigin,
    BriefStatus,
    CapitalPlan,
    Holding,
    PortfolioSnapshot,
    Recommendation,
    WeeklyBrief,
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
        id="rec-nvda-1",
        ticker="NVDA",
        action=Action.ADD,
        conviction=82,
        current_weight=5.42,
        target_weight=8.0,
        suggested_dollar_move=650.0,
        staged_entry_plan="Buy half now and half after earnings volatility settles.",
        main_reason="High-quality AI infrastructure compounder.",
        main_risk="Valuation leaves little room for execution errors.",
        best_counterargument="Execution risk remains elevated while multiples stay rich.",
        catalyst_window="3-12 months",
        source_item_ids=["source-1"],
        committee_review_id="review-1",
    )

    assert recommendation.action is Action.ADD
    assert recommendation.conviction == 82
    assert (
        recommendation.best_counterargument
        == "Execution risk remains elevated while multiples stay rich."
    )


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


def test_portfolio_and_weekly_brief_use_strict_snapshots() -> None:
    largest = Holding(
        ticker="MRVL",
        company_name="Marvell",
        asset_type="stock",
        shares=10,
    )
    snapshot = PortfolioSnapshot(
        holding_count=2,
        known_current_value=999.99,
        largest_holding=largest,
        tickers=["NVDA", "MRVL"],
    )
    brief = WeeklyBrief(
        id="brief-1",
        portfolio_snapshot=snapshot,
        capital_plan_snapshot=CapitalPlan(
            cash_available=100.0,
            incoming_capital=200.0,
            deployable_total=300.0,
            reserved_cash=0.0,
        ),
        source_item_ids=["source-1"],
        candidate_ids=["NVDA"],
        committee_review_ids=[],
        recommendation_ids=[],
        summary="Test brief status checks.",
        status=BriefStatus.COMPLETE,
    )
    brief_from_value = WeeklyBrief(
        id="brief-2",
        portfolio_snapshot=snapshot,
        capital_plan_snapshot=CapitalPlan(
            cash_available=100.0,
            incoming_capital=200.0,
            deployable_total=300.0,
            reserved_cash=0.0,
        ),
        source_item_ids=["source-1"],
        candidate_ids=["NVDA"],
        committee_review_ids=[],
        recommendation_ids=[],
        summary="Test brief status value.",
        status="complete",
    )

    assert brief.status is BriefStatus.COMPLETE
    assert brief.portfolio_snapshot.largest_holding is not None
    assert brief.portfolio_snapshot.tickers == ["NVDA", "MRVL"]
    assert brief_from_value.status is BriefStatus.COMPLETE
