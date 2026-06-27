from pathlib import Path

from mi_platform.portfolio import SEED_UPDATED_AT, default_capital_plan, load_seed_holdings, portfolio_snapshot


def test_load_seed_holdings_contains_screenshot_portfolio() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    tickers = {holding.ticker for holding in holdings}

    assert "NVDA" in tickers
    assert "MRVL" in tickers
    assert "VCX" in tickers
    assert len(holdings) == 26


def test_default_capital_plan_matches_user_cash() -> None:
    plan = default_capital_plan()

    assert plan.cash_available == 3006.53
    assert plan.incoming_capital == 20000.0
    assert plan.deployable_total == 23006.53
    assert plan.max_single_position_weight == 20.0
    assert plan.max_speculative_position_weight == 8.0


def test_portfolio_snapshot_totals_known_values() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    snapshot = portfolio_snapshot(holdings)

    assert snapshot.holding_count == 26
    assert snapshot.known_current_value == 13073.27
    assert snapshot.largest_holding is not None
    assert snapshot.largest_holding.ticker == "MRVL"


def test_seed_and_default_data_have_stable_timestamps() -> None:
    first = load_seed_holdings(Path("data/portfolio_seed.json"))
    second = load_seed_holdings(Path("data/portfolio_seed.json"))
    plan_a = default_capital_plan()
    plan_b = default_capital_plan()

    assert all(holding.updated_at == SEED_UPDATED_AT for holding in first)
    assert [holding.updated_at for holding in first] == [holding.updated_at for holding in second]
    assert plan_a.created_at == SEED_UPDATED_AT
    assert plan_a.updated_at == SEED_UPDATED_AT
    assert plan_a == plan_b


def test_portfolio_snapshot_empty_holdings_safe() -> None:
    snapshot = portfolio_snapshot([])

    assert snapshot.holding_count == 0
    assert snapshot.known_current_value == 0
    assert snapshot.largest_holding is None
