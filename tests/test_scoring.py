from pathlib import Path

from mi_platform.models import Action
from mi_platform.portfolio import default_capital_plan, load_seed_holdings
from mi_platform.scoring import recommend_action, score_candidate
from mi_platform.sources import collect_sources


def test_score_penalizes_missing_sources() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    sources, candidates = collect_sources(holdings)

    scored = score_candidate(candidates[0], holdings[0], sources)

    assert 0 <= scored.total_score <= 100
    assert scored.source_quality > 0
    assert scored.missing_evidence_penalty < 50


def test_recommendation_respects_speculative_cap() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    serv = next(holding for holding in holdings if holding.ticker == "SERV")
    candidate = next(item for item in candidates if item.ticker == "SERV")
    score = score_candidate(candidate, serv, source_items)

    recommendation = recommend_action(candidate, serv, score, default_capital_plan(), "review-serv")

    assert recommendation.action in {Action.HOLD, Action.TRIM, Action.SELL, Action.WATCH}
    assert recommendation.target_weight <= 8.0


def test_recommendation_can_add_high_quality_core_holding() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    nvda = next(holding for holding in holdings if holding.ticker == "NVDA")
    candidate = next(item for item in candidates if item.ticker == "NVDA")
    score = score_candidate(candidate, nvda, source_items)

    recommendation = recommend_action(candidate, nvda, score, default_capital_plan(), "review-nvda")

    assert recommendation.action in {Action.ADD, Action.HOLD}
    assert recommendation.conviction >= 50
