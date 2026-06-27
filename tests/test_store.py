from datetime import datetime, timezone
from pathlib import Path

import json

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


def test_store_migrates_legacy_recommendations_table(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    with store.connect() as connection:
        connection.execute("create table recommendations (ticker text primary key, payload text not null)")
        legacy_payload = json.dumps(
            {
                "ticker": "NVDA",
                "action": "add",
                "conviction": 80,
                "current_weight": 5.42,
                "target_weight": 8.0,
                "suggested_dollar_move": 650,
                "staged_entry_plan": "Buy in two equal tranches.",
                "main_reason": "Strong AI infrastructure fit.",
                "main_risk": "Valuation risk.",
                "catalyst_window": "3-12 months",
                "source_item_ids": ["source-1"],
                "committee_review_id": "review-1",
            }
        )
        connection.execute(
            "insert into recommendations (ticker, payload) values (?, ?)",
            ("NVDA", legacy_payload),
        )

    store.initialize()
    migrated = store.list_recommendations()[0]

    assert migrated.id == "rec-migrated-nvda"
    assert migrated.ticker == "NVDA"
    assert (
        migrated.best_counterargument
        == "Legacy recommendation did not include a best counterargument."
    )
    assert migrated.action.value == "add"


def test_store_migrates_recommendation_ids_in_legacy_weekly_briefs(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    with store.connect() as connection:
        connection.execute("create table recommendations (ticker text primary key, payload text not null)")
        legacy_recommendation_payload = json.dumps(
            {
                "ticker": "NVDA",
                "action": "add",
                "conviction": 80,
                "current_weight": 5.42,
                "target_weight": 8.0,
                "suggested_dollar_move": 650,
                "staged_entry_plan": "Buy in two equal tranches.",
                "main_reason": "Strong AI infrastructure fit.",
                "main_risk": "Valuation risk.",
                "catalyst_window": "3-12 months",
                "source_item_ids": ["source-1"],
                "committee_review_id": "review-1",
            }
        )
        connection.execute(
            "insert into recommendations (ticker, payload) values (?, ?)",
            ("NVDA", legacy_recommendation_payload),
        )

        connection.execute(
            """
            create table weekly_briefs (
                id text primary key,
                payload text not null,
                generated_at text not null
            );
            """
        )
        legacy_brief = WeeklyBrief(
            id="brief-legacy",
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
            recommendation_ids=["NVDA"],
            summary="Test brief.",
            status=BriefStatus.COMPLETE,
        )
        connection.execute(
            "insert into weekly_briefs (id, payload, generated_at) values (?, ?, ?)",
            (
                legacy_brief.id,
                legacy_brief.model_dump_json(),
                datetime(2026, 6, 26, tzinfo=timezone.utc).isoformat(),
            ),
        )

    store.initialize()
    migrated_brief = store.latest_weekly_brief()
    recommendations = store.list_recommendations()

    assert recommendations[0].id == "rec-migrated-nvda"
    assert migrated_brief is not None
    assert migrated_brief.recommendation_ids == ["rec-migrated-nvda"]


def test_store_rewrites_recommendation_ids_from_current_schema_recommendations(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    with store.connect() as connection:
        connection.execute(
            """
            create table recommendations (
                id text primary key,
                ticker text not null,
                payload text not null
            );
            """
        )
        current_recommendation_payload = json.dumps(
            {
                "id": "rec-migrated-nvda",
                "ticker": "NVDA",
                "action": "add",
                "conviction": 80,
                "current_weight": 5.42,
                "target_weight": 8.0,
                "suggested_dollar_move": 650,
                "staged_entry_plan": "Buy in two equal tranches.",
                "main_reason": "Strong AI infrastructure fit.",
                "main_risk": "Valuation risk.",
                "best_counterargument": "Legacy recommendation did not include a best counterargument.",
                "catalyst_window": "3-12 months",
                "source_item_ids": ["source-1"],
                "committee_review_id": "review-1",
            }
        )
        connection.execute(
            "insert into recommendations (id, ticker, payload) values (?, ?, ?)",
            (
                "rec-migrated-nvda",
                "NVDA",
                current_recommendation_payload,
            ),
        )
        connection.execute(
            """
            create table weekly_briefs (
                id text primary key,
                payload text not null,
                generated_at text not null
            );
            """
        )
        legacy_brief = WeeklyBrief(
            id="brief-current-schema-legacy-ids",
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
            recommendation_ids=["NVDA"],
            summary="Test brief.",
            status=BriefStatus.COMPLETE,
        )
        connection.execute(
            "insert into weekly_briefs (id, payload, generated_at) values (?, ?, ?)",
            (
                legacy_brief.id,
                legacy_brief.model_dump_json(),
                datetime(2026, 6, 26, tzinfo=timezone.utc).isoformat(),
            ),
        )

    store.initialize()
    migrated_brief = store.latest_weekly_brief()

    assert migrated_brief is not None
    assert migrated_brief.recommendation_ids == ["rec-migrated-nvda"]


def test_store_does_not_remap_ambiguous_ticker_recommendation_ids(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    with store.connect() as connection:
        connection.execute(
            """
            create table recommendations (
                id text primary key,
                ticker text not null,
                payload text not null
            );
            """
        )
        current_recommendation_payload_1 = json.dumps(
            {
                "id": "rec-nvda-1",
                "ticker": "NVDA",
                "action": "add",
                "conviction": 70,
                "current_weight": 5.42,
                "target_weight": 8.0,
                "suggested_dollar_move": 600,
                "staged_entry_plan": "Buy in two equal tranches.",
                "main_reason": "First recommendation.",
                "main_risk": "Execution risk.",
                "best_counterargument": "Reasonable concern.",
                "catalyst_window": "3-12 months",
                "source_item_ids": ["source-1"],
                "committee_review_id": "review-1",
            }
        )
        current_recommendation_payload_2 = json.dumps(
            {
                "id": "rec-nvda-2",
                "ticker": "NVDA",
                "action": "trim",
                "conviction": 60,
                "current_weight": 5.42,
                "target_weight": 7.0,
                "suggested_dollar_move": 200,
                "staged_entry_plan": "Trim half and reassess.",
                "main_reason": "Second recommendation.",
                "main_risk": "Timing risk.",
                "best_counterargument": "Could be valid.",
                "catalyst_window": "1-3 months",
                "source_item_ids": ["source-1"],
                "committee_review_id": "review-2",
            }
        )
        connection.executemany(
            "insert into recommendations (id, ticker, payload) values (?, ?, ?)",
            [
                ("rec-nvda-1", "NVDA", current_recommendation_payload_1),
                ("rec-nvda-2", "NVDA", current_recommendation_payload_2),
            ],
        )

        connection.execute(
            """
            create table weekly_briefs (
                id text primary key,
                payload text not null,
                generated_at text not null
            );
            """
        )
        legacy_like_brief = WeeklyBrief(
            id="brief-ambiguous-ids",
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
            recommendation_ids=["NVDA"],
            summary="Ambiguous recommendation ids.",
            status=BriefStatus.COMPLETE,
        )
        connection.execute(
            "insert into weekly_briefs (id, payload, generated_at) values (?, ?, ?)",
            (
                legacy_like_brief.id,
                legacy_like_brief.model_dump_json(),
                datetime(2026, 6, 26, tzinfo=timezone.utc).isoformat(),
            ),
        )

    store.initialize()
    migrated_brief = store.latest_weekly_brief()

    assert migrated_brief is not None
    assert migrated_brief.recommendation_ids == ["NVDA"]


def test_list_holdings_is_ordered_by_ticker(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    store.initialize()
    store.save_holdings(
        [
            Holding(
                ticker="MRVL",
                company_name="Marvell",
                asset_type="stock",
                shares=10,
            ),
            Holding(
                ticker="AAPL",
                company_name="Apple",
                asset_type="stock",
                shares=5,
            ),
            Holding(
                ticker="NVDA",
                company_name="Nvidia",
                asset_type="stock",
                shares=4,
            ),
        ]
    )

    assert [holding.ticker for holding in store.list_holdings()] == ["MRVL", "AAPL", "NVDA"]


def test_list_holdings_preserves_save_order(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    store.initialize()

    store.save_holdings(
        [
            Holding(
                ticker="MRVL",
                company_name="Marvell",
                asset_type="stock",
                shares=10,
            ),
            Holding(
                ticker="NVDA",
                company_name="Nvidia",
                asset_type="stock",
                shares=4,
            ),
        ]
    )

    assert [holding.ticker for holding in store.list_holdings()] == ["MRVL", "NVDA"]


def test_save_holdings_replaces_existing_snapshot(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    store.initialize()

    store.save_holdings(
        [
            Holding(
                ticker="MRVL",
                company_name="Marvell",
                asset_type="stock",
                shares=10,
            ),
            Holding(
                ticker="NVDA",
                company_name="Nvidia",
                asset_type="stock",
                shares=4,
            ),
        ]
    )

    store.save_holdings(
        [
            Holding(
                ticker="AAPL",
                company_name="Apple",
                asset_type="stock",
                shares=5,
            )
        ]
    )

    assert [holding.ticker for holding in store.list_holdings()] == ["AAPL"]
