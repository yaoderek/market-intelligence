from pathlib import Path

from mi_platform.models import CandidateOrigin, SourceType
from mi_platform.portfolio import load_seed_holdings
from mi_platform.sources import collect_sources


def test_collect_sources_creates_traceable_items() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))[:2]

    sources, candidates = collect_sources(holdings)

    assert sources
    assert all(source.url.startswith("https://") for source in sources)
    assert {SourceType.COMPANY, SourceType.SOCIAL}.issubset({source.source_type for source in sources})
    assert {candidate.origin for candidate in candidates} == {CandidateOrigin.PORTFOLIO}
    assert candidates[0].source_item_ids


def test_collect_sources_limits_noise_for_v1() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))

    sources, candidates = collect_sources(holdings)

    assert len(candidates) == 26
    assert len(sources) <= 104
