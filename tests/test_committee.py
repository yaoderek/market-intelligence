from pathlib import Path

from mi_platform.committee import DeterministicCommitteeClient
from mi_platform.portfolio import load_seed_holdings
from mi_platform.scoring import score_candidate
from mi_platform.sources import collect_sources


def test_deterministic_committee_returns_adversarial_review() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    sources, candidates = collect_sources(holdings)
    candidate = next(item for item in candidates if item.ticker == "NVDA")
    holding = next(item for item in holdings if item.ticker == "NVDA")
    score = score_candidate(candidate, holding, sources)

    review = DeterministicCommitteeClient().review(candidate, score, sources)

    assert review.candidate_id == "NVDA"
    assert "Bull" in review.bull_case
    assert "Bear" in review.bear_case
    assert review.evidence_source_ids
    assert 0 <= review.confidence <= 100
