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

    recommendation = recommend_action(
        candidate,
        serv,
        score,
        source_items,
        default_capital_plan(),
        "review-serv",
    )

    assert recommendation.action in {Action.HOLD, Action.TRIM, Action.SELL, Action.WATCH}
    assert recommendation.target_weight <= 8.0


def test_recommendation_can_add_high_quality_core_holding() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    nvda = next(holding for holding in holdings if holding.ticker == "NVDA")
    candidate = next(item for item in candidates if item.ticker == "NVDA")
    score = score_candidate(candidate, nvda, source_items)

    recommendation = recommend_action(
        candidate,
        nvda,
        score,
        source_items,
        default_capital_plan(),
        "review-nvda",
    )

    assert recommendation.action in {Action.ADD, Action.HOLD}
    assert recommendation.conviction >= 50


def test_recommendation_returns_watch_when_evidence_is_thin() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    nvda = next(holding for holding in holdings if holding.ticker == "NVDA")
    candidate = next(item for item in candidates if item.ticker == "NVDA")
    thin_candidate = candidate.model_copy(
        update={"source_item_ids": [candidate.source_item_ids[0]]}
    )

    score = score_candidate(thin_candidate, nvda, source_items)

    recommendation = recommend_action(
        thin_candidate,
        nvda,
        score,
        source_items,
        default_capital_plan(),
        "review-nvda-thin-evidence",
    )

    assert recommendation.action == Action.WATCH
    assert recommendation.target_weight == recommendation.current_weight
    assert recommendation.suggested_dollar_move == 0.0
    assert "evidence is insufficient" in recommendation.main_reason.lower()


def test_recommendation_surfaces_source_titles_and_publishers() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    nvda = next(holding for holding in holdings if holding.ticker == "NVDA")
    candidate = next(item for item in candidates if item.ticker == "NVDA")
    score = score_candidate(candidate, nvda, source_items)

    recommendation = recommend_action(
        candidate,
        nvda,
        score,
        source_items,
        default_capital_plan(),
        "review-nvda-evidence",
    )

    evidence_blob = recommendation.main_reason + recommendation.best_counterargument
    source = next(
        item for item in source_items if item.id in recommendation.source_item_ids
    )
    assert source.title in evidence_blob
    assert source.publisher in evidence_blob


def test_recommendation_handles_missing_holding_weight() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    no_weight_holding = next(
        holding for holding in holdings if holding.ticker == "NVDA"
    ).model_copy(update={"portfolio_weight": None})
    candidate = next(item for item in candidates if item.ticker == "NVDA")
    score = score_candidate(candidate, no_weight_holding, source_items)

    recommendation = recommend_action(
        candidate,
        no_weight_holding,
        score,
        source_items,
        default_capital_plan(),
        "review-nvda-noweight",
    )

    assert recommendation.current_weight == 0.0
    assert isinstance(recommendation.target_weight, float)


def test_recommendation_trims_overweight_when_evidence_is_thin() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    serv = next(holding for holding in holdings if holding.ticker == "SERV")
    candidate = next(item for item in candidates if item.ticker == "SERV").model_copy(
        update={"source_item_ids": []},
    )
    thin_overweight_holding = serv.model_copy(update={"portfolio_weight": 12.0})
    score = score_candidate(candidate, thin_overweight_holding, source_items)

    recommendation = recommend_action(
        candidate,
        thin_overweight_holding,
        score,
        source_items,
        default_capital_plan(),
        "review-serv-overweight",
    )

    assert recommendation.action == Action.TRIM
    assert recommendation.target_weight == 8.0
    assert "trim" in recommendation.staged_entry_plan.lower()
    assert "recommending watch" not in recommendation.main_reason.lower()
    assert "trim" in recommendation.main_reason.lower()
    assert "guardrail" in recommendation.main_reason.lower()
    assert recommendation.current_weight == 12.0


def test_recommendation_trims_speculative_overweight_using_holding_tags() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    serv = next(holding for holding in holdings if holding.ticker == "SERV")
    candidate = next(item for item in candidates if item.ticker == "SERV").model_copy(
        update={"source_item_ids": [], "themes": []},
    )
    thin_overweight_holding = serv.model_copy(update={"portfolio_weight": 12.0})
    score = score_candidate(candidate, thin_overweight_holding, source_items)

    recommendation = recommend_action(
        candidate,
        thin_overweight_holding,
        score,
        source_items,
        default_capital_plan(),
        "review-serv-overweight-holding-tags",
    )

    assert recommendation.action == Action.TRIM
    assert recommendation.target_weight == 8.0


def test_recommendation_does_not_sell_non_held_poor_candidate() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    candidate = next(item for item in candidates if item.ticker == "NVDA").model_copy(
        update={"source_item_ids": [], "themes": []},
    )
    score = score_candidate(candidate, None, source_items)

    recommendation = recommend_action(
        candidate,
        None,
        score,
        source_items,
        default_capital_plan(),
        "review-nvda-no-holding",
    )

    assert recommendation.action == Action.AVOID
    assert recommendation.current_weight == 0.0
    assert recommendation.target_weight == 0.0
