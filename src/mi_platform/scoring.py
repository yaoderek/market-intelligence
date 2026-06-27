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


SPECULATIVE_TAGS = {
    "speculative",
    "quantum",
    "space",
    "robotics",
    "nuclear",
    "private-markets",
}
CORE_TAGS = {"mega-cap", "etf", "core"}
EVIDENCE_SOURCE_THRESHOLD = 2
SOURCE_QUALITY_WARNING_THRESHOLD = 40
MISSING_PENALTY_WARNING_THRESHOLD = 30


def _evidence_statement(
    action: Action,
    evidence_is_thin: bool,
    evidence_count: int,
) -> tuple[str, str]:
    if not evidence_is_thin:
        return (
            "Evidence is sufficient for active sizing.",
            "Execution risk remains.",
        )

    coverage = (
        f"Evidence coverage is only {evidence_count} source(s), below the "
        f"{EVIDENCE_SOURCE_THRESHOLD}-source minimum."
    )
    if action is Action.WATCH:
        return (
            "Evidence is insufficient; this recommendation stays watch-only until more sources are available.",
            f"{coverage} Evidence remains thin; no position changes until confidence improves.",
        )
    if action is Action.TRIM:
        return (
            "Evidence is thin, so this trims only to the guardrail instead of adding.",
            f"{coverage} Evidence is thin; trimming to the guardrail is the safer move.",
        )
    if action is Action.AVOID:
        return (
            "Evidence is thin and the score case is weak; avoid adding a new position.",
            f"{coverage} Avoiding new risk until evidence and score improve.",
        )
    if action is Action.SELL:
        return (
            "Evidence is thin and score quality is poor; de-risking remains warranted.",
            f"{coverage} Thin evidence does not change the need to reduce exposure.",
        )
    return (
        "Evidence is thin, so additional corroboration is needed before increasing allocation.",
        coverage,
    )


def _clamp(value: float, low: int = 0, high: int = 100) -> int:
    return int(max(low, min(high, round(value))))


def _sources_for(candidate: CandidateIdea, sources: list[SourceItem]) -> list[SourceItem]:
    ids = set(candidate.source_item_ids)
    return [source for source in sources if source.id in ids]


def _current_weight(holding: Holding | None) -> float:
    return holding.portfolio_weight if holding and holding.portfolio_weight is not None else 0.0


def _evidence_lines(candidate: CandidateIdea, sources: list[SourceItem]) -> list[str]:
    relevant = _sources_for(candidate, sources)
    return [
        f"{item.source_type.value.upper()} from {item.publisher}: {item.title}"
        for item in relevant[:3]
    ]


def score_candidate(
    candidate: CandidateIdea,
    holding: Holding | None,
    sources: list[SourceItem],
) -> ScoreBreakdown:
    relevant_sources = _sources_for(candidate, sources)
    source_quality = _clamp(
        sum(source.credibility_score for source in relevant_sources)
        / max(len(relevant_sources), 1),
    )
    novelty = _clamp(
        sum(source.novelty_score for source in relevant_sources)
        / max(len(relevant_sources), 1),
    )
    has_social = any(source.source_type is SourceType.SOCIAL for source in relevant_sources)
    has_company = any(source.source_type is SourceType.COMPANY for source in relevant_sources)
    tags = set(candidate.themes)
    current_weight = _current_weight(holding)
    gain_loss = (
        holding.unrealized_gain_loss if holding and holding.unrealized_gain_loss is not None else 0
    )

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
        - missing_penalty * 0.01,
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
    current_weight = _current_weight(holding)
    has_holding = holding is not None
    relevant_sources = _sources_for(candidate, sources)
    evidence_lines = _evidence_lines(candidate, sources)
    holding_tags = set(holding.tags) if holding else set()
    evidence_is_thin = (
        len(relevant_sources) < EVIDENCE_SOURCE_THRESHOLD
        or score.source_quality < SOURCE_QUALITY_WARNING_THRESHOLD
        or score.missing_evidence_penalty > MISSING_PENALTY_WARNING_THRESHOLD
    )
    tags = set(candidate.themes) | holding_tags
    cap = (
        capital_plan.max_speculative_position_weight
        if tags & SPECULATIVE_TAGS
        else capital_plan.max_single_position_weight
    )

    if current_weight > cap:
        action = Action.TRIM
        target_weight = cap
        staged_entry = (
            "Trim to the guardrail limit; add to this position only after additional evidence."
        )
    elif has_holding and score.total_score < 42:
        action = Action.SELL
        target_weight = 0.0
        staged_entry = "No staged buy. Revisit after new evidence or catalyst."
    elif score.total_score < 42:
        action = Action.AVOID
        target_weight = current_weight
        staged_entry = "Avoid taking a new position until stronger evidence and sizing case emerge."
    elif evidence_is_thin:
        action = Action.WATCH
        target_weight = current_weight
        staged_entry = "Wait for additional evidence before changing allocation."
    elif score.total_score >= 70 and current_weight < cap:
        action = Action.ADD
        target_weight = min(cap, max(current_weight + 2.5, 5.0))
        staged_entry = (
            "Buy in two equal tranches: one now and one after the next major catalyst."
        )
    elif score.total_score < 52 or current_weight > cap:
        action = Action.TRIM
        target_weight = min(current_weight, cap)
        staged_entry = "No staged buy. Revisit after new evidence or catalyst."
    else:
        action = Action.HOLD
        target_weight = min(current_weight, cap)
        staged_entry = "No staged buy. Revisit after new evidence or catalyst."

    suggested_dollar_move = round(
        ((target_weight or 0) - (current_weight or 0))
        / 100
        * capital_plan.deployable_total,
        2,
    )

    evidence_line = (
        " | ".join(evidence_lines)
        if evidence_lines
        else "No matching evidence sources found."
    )
    evidence_count = len(relevant_sources)
    weak_scores = sorted(
        {
            "speculative_risk": score.speculative_risk,
            "concentration_risk": score.concentration_risk,
            "source_quality": score.source_quality,
            "novelty": score.novelty,
            "valuation_sanity": score.valuation_sanity,
            "portfolio_fit": score.portfolio_fit,
            "catalyst_strength": score.catalyst_strength,
        }.items(),
        key=lambda item: item[1],
    )[:2]
    weak_points = ", ".join(f"{label}={value}/100" for label, value in weak_scores)
    weakest_dimension, weakest_value = weak_scores[0]
    evidence_statement, counter_tail = _evidence_statement(
        action, evidence_is_thin, evidence_count
    )
    counter = (
        f"Primary weakness is {weakest_dimension.replace('_', ' ')} at {weakest_value}; "
        f"other pressure points: {weak_points}. {counter_tail}"
    )

    return Recommendation(
        id=f"rec-{committee_review_id}-{candidate.id.lower()}",
        ticker=candidate.ticker,
        action=action,
        conviction=score.total_score,
        current_weight=current_weight,
        target_weight=round(target_weight, 2),
        suggested_dollar_move=0.0 if action is Action.WATCH else suggested_dollar_move,
        staged_entry_plan=staged_entry,
        main_reason=(
            f"Score {score.total_score}/100 with portfolio fit {score.portfolio_fit}/100. "
            f"{evidence_statement} Evidence: {evidence_line}"
        ),
        main_risk=(
            f"Speculative risk {score.speculative_risk}/100 and concentration risk "
            f"{score.concentration_risk}/100."
        ),
        best_counterargument=(
            f"{counter} "
        ).strip(),
        catalyst_window="3-12 months, with 2-8 week entry timing review.",
        source_item_ids=[item.id for item in relevant_sources[:3]],
        committee_review_id=committee_review_id,
    )
