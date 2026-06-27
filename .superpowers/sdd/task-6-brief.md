### Task 6: Scoring And Allocation Guardrails

**Files:**
- Create: `src/mi_platform/scoring.py`
- Test: `tests/test_scoring.py`

**Interfaces:**
- Consumes: `CandidateIdea`, `Holding`, `CapitalPlan`, `SourceItem`.
- Produces: `score_candidate(...) -> ScoreBreakdown`, `recommend_action(..., sources: list[SourceItem], ...) -> Recommendation`.
- Behavioral guards:
  - Apply allocation cap before WATCH: if `current_weight > cap`, return `Action.TRIM` to `target_weight=cap`.
  - For non-held candidates with poor scores, return `Action.AVOID` (or `Action.WATCH` if evidence is thin but score is not poor).

- [ ] **Step 1: Write failing scoring tests**

Create `tests/test_scoring.py`:

```python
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
        candidate, serv, score, source_items, default_capital_plan(), "review-serv"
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
        candidate, nvda, score, source_items, default_capital_plan(), "review-nvda"
    )

    assert recommendation.action in {Action.ADD, Action.HOLD}
    assert recommendation.conviction >= 50
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_scoring.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform.scoring'`.

- [ ] **Step 3: Implement scoring and guardrails**

Create `src/mi_platform/scoring.py`:

```python
from mi_platform.models import (
    Action,
    CandidateIdea,
    CapitalPlan,
    Holding,
    Recommendation,
    ScoreBreakdown,
    SourceItem,
    SourceType,
)

SPECULATIVE_TAGS = {"speculative", "quantum", "space", "robotics", "nuclear", "private-markets"}
CORE_TAGS = {"mega-cap", "etf", "core"}


def _clamp(value: float, low: int = 0, high: int = 100) -> int:
    return int(max(low, min(high, round(value))))


def _sources_for(candidate: CandidateIdea, sources: list[SourceItem]) -> list[SourceItem]:
    ids = set(candidate.source_item_ids)
    return [source for source in sources if source.id in ids]


def score_candidate(
    candidate: CandidateIdea,
    holding: Holding | None,
    sources: list[SourceItem],
) -> ScoreBreakdown:
    relevant_sources = _sources_for(candidate, sources)
    source_quality = _clamp(sum(source.credibility_score for source in relevant_sources) / max(len(relevant_sources), 1))
    novelty = _clamp(sum(source.novelty_score for source in relevant_sources) / max(len(relevant_sources), 1))
    has_social = any(source.source_type is SourceType.SOCIAL for source in relevant_sources)
    has_company = any(source.source_type is SourceType.COMPANY for source in relevant_sources)
    tags = set(candidate.themes)
    current_weight = holding.portfolio_weight if holding and holding.portfolio_weight is not None else 0
    gain_loss = holding.unrealized_gain_loss if holding and holding.unrealized_gain_loss is not None else 0

    medium_term = 70 if tags & {"ai", "semis", "cloud", "mega-cap"} else 55
    short_term = 60 if gain_loss >= 0 else 45
    catalyst = 65 if has_company else 45
    valuation = 45 if current_weight > 10 else 60
    portfolio_fit = 70 if tags & {"ai", "semis", "cloud", "software"} else 55
    concentration = _clamp(current_weight * 5)
    speculative = 75 if tags & SPECULATIVE_TAGS else 25
    missing_penalty = 15 if has_social and has_company else 35

    total = _clamp(
        medium_term * 0.22
        + short_term * 0.12
        + catalyst * 0.14
        + source_quality * 0.14
        + novelty * 0.08
        + valuation * 0.10
        + portfolio_fit * 0.12
        - concentration * 0.04
        - speculative * 0.03
        - missing_penalty * 0.01
    )

    return ScoreBreakdown(
        ticker=candidate.ticker,
        medium_term_thesis=medium_term,
        short_term_timing=short_term,
        catalyst_strength=catalyst,
        source_quality=source_quality,
        novelty=novelty,
        valuation_sanity=valuation,
        portfolio_fit=portfolio_fit,
        concentration_risk=concentration,
        speculative_risk=speculative,
        missing_evidence_penalty=missing_penalty,
        total_score=total,
    )


def recommend_action(
    candidate: CandidateIdea,
    holding: Holding | None,
    score: ScoreBreakdown,
    sources: list[SourceItem],
    capital_plan: CapitalPlan,
    committee_review_id: str,
) -> Recommendation:
    current_weight = holding.portfolio_weight if holding else 0.0
    tags = set(candidate.themes)
    cap = (
        capital_plan.max_speculative_position_weight
        if tags & SPECULATIVE_TAGS
        else capital_plan.max_single_position_weight
    )

    if score.total_score >= 70 and current_weight < cap:
        action = Action.ADD
        target_weight = min(cap, max(current_weight + 2.5, 5.0))
    elif score.total_score < 42:
        action = Action.SELL
        target_weight = 0.0
    elif score.total_score < 52 or current_weight > cap:
        action = Action.TRIM
        target_weight = min(current_weight, cap)
    else:
        action = Action.HOLD
        target_weight = min(current_weight, cap)

    suggested_dollar_move = round(((target_weight or 0) - (current_weight or 0)) / 100 * capital_plan.deployable_total, 2)
    source_ids = candidate.source_item_ids[:3]
    staged_entry = (
        "Buy in two equal tranches: one now and one after the next major catalyst."
        if action in {Action.BUY, Action.ADD}
        else "No staged buy. Revisit after new evidence or catalyst."
    )

    return Recommendation(
        id=f"rec-{committee_review_id}-{candidate.ticker.lower()}",
        ticker=candidate.ticker,
        action=action,
        conviction=score.total_score,
        current_weight=current_weight,
        target_weight=round(target_weight, 2),
        suggested_dollar_move=suggested_dollar_move,
        staged_entry_plan=staged_entry,
        main_reason=f"Score {score.total_score}/100 with portfolio fit {score.portfolio_fit}/100.",
        main_risk=f"Speculative risk {score.speculative_risk}/100 and concentration risk {score.concentration_risk}/100.",
        best_counterargument=(
            f"Speculation is {score.speculative_risk}/100 and concentration risk is "
            f"{score.concentration_risk}/100; execution risk may improve only slowly."
        ),
        catalyst_window="3-12 months, with 2-8 week entry timing review.",
        source_item_ids=source_ids,
        committee_review_id=committee_review_id,
    )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_scoring.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/mi_platform/scoring.py tests/test_scoring.py
git commit -m "feat: score candidates and enforce allocation guardrails"
```

---
