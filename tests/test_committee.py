from pathlib import Path

from mi_platform.committee import DeterministicCommitteeClient
from mi_platform.committee import build_committee_client
from mi_platform.config import Settings, get_settings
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


def test_deterministic_committee_marks_thin_evidence_missing() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    sources, candidates = collect_sources(holdings)
    candidate = next(item for item in candidates if item.ticker == "NVDA")
    thin_candidate = candidate.model_copy(update={"source_item_ids": [candidate.source_item_ids[1]]})
    holding = next(item for item in holdings if item.ticker == "NVDA")
    score = score_candidate(thin_candidate, holding, sources)

    review = DeterministicCommitteeClient().review(thin_candidate, score, sources)

    joined = " ".join(review.missing_evidence)
    assert "Only one stored source is attached" in joined
    assert "source quality" in joined.lower()
    assert "missing evidence penalty" in joined.lower()


def test_build_committee_client_falls_back_without_api_key(monkeypatch) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("MI_USE_OPENAI_COMMITTEE", "true")
    monkeypatch.delenv("MI_OPENAI_API_KEY", raising=False)

    client_from_settings = build_committee_client(
        settings=Settings(use_openai_committee=True, openai_api_key=None)
    )
    client_from_env = build_committee_client()

    assert isinstance(client_from_settings, DeterministicCommitteeClient)
    assert isinstance(client_from_env, DeterministicCommitteeClient)
