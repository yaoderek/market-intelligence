from pathlib import Path

from mi_platform.models import (
    Action,
    BriefStatus,
    Holding,
    PortfolioSnapshot,
    Recommendation,
    SourceItem,
    SourceType,
    WeeklyBrief,
    CapitalPlan,
)
from mi_platform.portfolio import load_seed_holdings
from mi_platform.store import MarketStore


def test_store_round_trips_holdings(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    store.initialize()
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))

    store.save_holdings(holdings)

    assert len(store.list_holdings()) == 26
    assert store.list_holdings()[0].ticker == "MRVL"


def test_store_round_trips_brief(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    store.initialize()
    source = SourceItem(
        id="source-1",
        url="https://example.com/nvda",
        title="Nvidia source",
        publisher="Example",
        source_type=SourceType.NEWS,
        credibility_score=70,
        novelty_score=40,
        tickers=["NVDA"],
        relevance_reason="Test source.",
    )
    recommendation = Recommendation(
        id="rec-nvda-1",
        ticker="NVDA",
        action=Action.ADD,
        conviction=80,
        current_weight=5.42,
        target_weight=8.0,
        suggested_dollar_move=650,
        staged_entry_plan="Buy in two equal tranches.",
        main_reason="Strong AI infrastructure fit.",
        main_risk="Valuation risk.",
        best_counterargument="Execution still uncertain.",
        catalyst_window="3-12 months",
        source_item_ids=["source-1"],
        committee_review_id="review-1",
    )
    brief = WeeklyBrief(
        id="brief-1",
        portfolio_snapshot=PortfolioSnapshot(
            holding_count=1,
            known_current_value=866.38,
            largest_holding=Holding(
                ticker="NVDA",
                company_name="Nvidia",
                asset_type="stock",
                current_value=866.38,
                shares=4.5,
            ),
            tickers=["NVDA"],
        ),
        capital_plan_snapshot=CapitalPlan(
            cash_available=100.0,
            incoming_capital=200.0,
            deployable_total=300.0,
            reserved_cash=0.0,
        ),
        source_item_ids=["source-1"],
        candidate_ids=["NVDA"],
        committee_review_ids=["review-1"],
        recommendation_ids=["rec-nvda-1"],
        summary="Test brief.",
        status=BriefStatus.COMPLETE,
    )

    store.save_sources([source])
    store.save_recommendations([recommendation])
    store.save_weekly_brief(brief)

    assert store.latest_weekly_brief().id == "brief-1"
    assert store.list_sources()[0].id == "source-1"


def test_store_allows_multiple_recommendations_for_same_ticker(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    store.initialize()
    recommendations = [
        Recommendation(
            id="rec-nvda-1",
            ticker="NVDA",
            action=Action.ADD,
            conviction=70,
            current_weight=5.42,
            target_weight=7.0,
            suggested_dollar_move=600,
            staged_entry_plan="Buy in two equal tranches.",
            main_reason="First rec.",
            main_risk="Execution risk.",
            best_counterargument="Counterargument one.",
            catalyst_window="3-12 months",
            source_item_ids=[],
            committee_review_id="review-1",
        ),
        Recommendation(
            id="rec-nvda-2",
            ticker="NVDA",
            action=Action.TRIM,
            conviction=60,
            current_weight=5.42,
            target_weight=6.0,
            suggested_dollar_move=200,
            staged_entry_plan="Trim half then wait.",
            main_reason="Refinement after phase.",
            main_risk="Timing risk.",
            best_counterargument="Counterargument two.",
            catalyst_window="1-3 months",
            source_item_ids=[],
            committee_review_id="review-2",
        ),
    ]

    store.save_recommendations(recommendations)
    listed = store.list_recommendations()

    assert len(listed) == 2
    assert [item.id for item in listed] == ["rec-nvda-1", "rec-nvda-2"]
