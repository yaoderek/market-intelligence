from pathlib import Path

from mi_platform.models import CandidateOrigin, SourceType
from mi_platform.portfolio import load_seed_holdings
from mi_platform.sources import collect_sources


def test_collect_sources_creates_traceable_items() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))[:2]

    sources, candidates = collect_sources(holdings)

    assert sources
    assert all(source.url.startswith("https://") for source in sources)
    assert all("google.com/search" not in source.url.lower() for source in sources)
    source_types = {source.source_type for source in sources}
    assert SourceType.SOCIAL in source_types
    assert SourceType.COMPANY in source_types
    assert SourceType.MARKET in source_types
    assert {candidate.origin for candidate in candidates} >= {
        CandidateOrigin.PORTFOLIO,
        CandidateOrigin.ADJACENT_THEME,
        CandidateOrigin.OUTSIDE_RADAR,
    }
    assert {candidate.id for candidate in candidates} >= {"TSM", "outside-radar-ipo-calendar"}
    assert all(source.summary.strip() for source in sources)
    assert all(source.relevance_reason.strip() for source in sources)
    assert any("sec.gov/cgi-bin/browse-edgar" in source.url for source in sources)
    assert any("finance.yahoo.com/quote/" in source.url for source in sources)
    assert any("hn.algolia.com/api/v1/search" in source.url for source in sources)


def test_collect_sources_limits_noise_for_v1() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))

    sources, candidates = collect_sources(holdings)

    assert len(candidates) == 28
    assert {candidate.origin for candidate in candidates} >= {
        CandidateOrigin.PORTFOLIO,
        CandidateOrigin.ADJACENT_THEME,
        CandidateOrigin.OUTSIDE_RADAR,
    }
    assert any(candidate.origin == CandidateOrigin.ADJACENT_THEME for candidate in candidates)
    assert any(candidate.origin == CandidateOrigin.OUTSIDE_RADAR for candidate in candidates)
    assert len(sources) <= 104
