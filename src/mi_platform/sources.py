from collections import defaultdict
from urllib.parse import quote_plus

from mi_platform.models import CandidateIdea, CandidateOrigin, Holding, SourceItem, SourceType


ADJACENT_THEME_CANDIDATE_TICKER = "TSM"
ADJACENT_THEME_CANDIDATE_ID = ADJACENT_THEME_CANDIDATE_TICKER
OUTSIDE_RADAR_CANDIDATE_ID = "outside-radar-ipo-calendar"
OUTSIDE_RADAR_TICKER = "IPO-RADAR"


def _source_id(ticker: str, source_type: SourceType, suffix: str) -> str:
    return f"{ticker.lower()}-{source_type.value}-{suffix}"


def company_source(holding: Holding) -> SourceItem:
    query = quote_plus(holding.ticker)
    return SourceItem(
        id=_source_id(holding.ticker, SourceType.COMPANY, "sec-filings"),
        url=(
            "https://www.sec.gov/cgi-bin/browse-edgar"
            f"?CIK={query}&owner=exclude&action=getcompany"
        ),
        title=f"{holding.company_name} SEC filing index",
        publisher="SEC EDGAR",
        tickers=[holding.ticker],
        themes=holding.tags,
        source_type=SourceType.COMPANY,
        credibility_score=72,
        novelty_score=22,
        summary=(
            f"SEC filing index for {holding.company_name}; use filings for durable "
            "company disclosures and historical filings."
        ),
        relevance_reason=(
            "Grounds thesis work in company filing artifacts. Coverage may vary by filing "
            "entity and jurisdiction."
        ),
    )


def social_source(holding: Holding) -> SourceItem:
    query = quote_plus(f"{holding.ticker} {holding.company_name}")
    return SourceItem(
        id=_source_id(holding.ticker, SourceType.SOCIAL, "hn-query"),
        url=f"https://hn.algolia.com/api/v1/search?query={query}&tags=story",
        title=f"Hacker News discussion query for {holding.ticker}",
        publisher="Hacker News Algolia API",
        tickers=[holding.ticker],
        themes=holding.tags,
        source_type=SourceType.SOCIAL,
        credibility_score=38,
        novelty_score=52,
        summary=f"Operator and community signal query for {holding.ticker}.",
        relevance_reason=(
            "Community-signal query for operator/product context. This is non-authoritative "
            "and should not be treated as primary evidence."
        ),
    )


def market_source(holding: Holding) -> SourceItem:
    return SourceItem(
        id=_source_id(holding.ticker, SourceType.MARKET, "quote"),
        url=f"https://finance.yahoo.com/quote/{holding.ticker}",
        title=f"{holding.ticker} public market quote",
        publisher="Yahoo Finance",
        tickers=[holding.ticker],
        themes=holding.tags,
        source_type=SourceType.MARKET,
        credibility_score=60,
        novelty_score=20,
        summary=f"Public quote and market snapshot page for {holding.ticker}.",
        relevance_reason="Provides price, market movement, and basic market context.",
    )


def outside_radar_source() -> SourceItem:
    return SourceItem(
        id=_source_id(OUTSIDE_RADAR_TICKER, SourceType.NEWS, "ipo-calendar"),
        url="https://www.nasdaq.com/market-activity/ipos",
        title="IPO and new-issue listing calendar",
        publisher="Nasdaq",
        tickers=[OUTSIDE_RADAR_TICKER],
        themes=["ipo", "outside-radar"],
        source_type=SourceType.NEWS,
        credibility_score=45,
        novelty_score=68,
        summary="Public IPO calendar for outside-radar discovery of newly listed or emerging issues.",
        relevance_reason="Outside-radar discovery source to find potential adjacent opportunities.",
    )


def _adjacent_theme_holdings(holdings: list[Holding], limit: int = 4) -> list[str]:
    return [
        holding.ticker
        for holding in holdings
        if "semis" in {tag.lower() for tag in holding.tags}
    ][:limit]


def adjacent_theme_candidate_sources() -> tuple[SourceItem, SourceItem, SourceItem]:
    adjacent = Holding(
        ticker=ADJACENT_THEME_CANDIDATE_TICKER,
        company_name="Taiwan Semiconductor",
        asset_type="stock",
        tags=["semis", "supply-chain"],
    )
    return (
        company_source(adjacent),
        social_source(adjacent),
        market_source(adjacent),
    )


def collect_sources(holdings: list[Holding]) -> tuple[list[SourceItem], list[CandidateIdea]]:
    sources: list[SourceItem] = []
    source_ids_by_ticker: dict[str, list[str]] = defaultdict(list)
    candidates: list[CandidateIdea] = []

    for holding in holdings:
        for source in (company_source(holding), social_source(holding), market_source(holding)):
            sources.append(source)
            source_ids_by_ticker[holding.ticker].append(source.id)

        candidates.append(
            CandidateIdea(
                id=holding.ticker,
                ticker=holding.ticker,
                company_name=holding.company_name,
                origin=CandidateOrigin.PORTFOLIO,
                themes=holding.tags,
                related_holdings=[],
                source_item_ids=source_ids_by_ticker[holding.ticker],
                freshness_score=55,
                initial_score=50,
                status="active",
            )
        )

    adjacent_sources = adjacent_theme_candidate_sources()
    for source in adjacent_sources:
        sources.append(source)
        source_ids_by_ticker[ADJACENT_THEME_CANDIDATE_TICKER].append(source.id)
    candidates.append(
        CandidateIdea(
            id=ADJACENT_THEME_CANDIDATE_ID,
            ticker=ADJACENT_THEME_CANDIDATE_TICKER,
            company_name="Taiwan Semiconductor",
            origin=CandidateOrigin.ADJACENT_THEME,
            themes=["semis", "supply-chain"],
            related_holdings=_adjacent_theme_holdings(holdings),
            source_item_ids=source_ids_by_ticker[ADJACENT_THEME_CANDIDATE_TICKER],
            freshness_score=52,
            initial_score=44,
            status="active",
        )
    )

    outside_source = outside_radar_source()
    sources.append(outside_source)
    source_ids_by_ticker[OUTSIDE_RADAR_TICKER].append(outside_source.id)
    candidates.append(
        CandidateIdea(
            id=OUTSIDE_RADAR_CANDIDATE_ID,
            ticker=OUTSIDE_RADAR_TICKER,
            company_name="IPO Radar",
            origin=CandidateOrigin.OUTSIDE_RADAR,
            themes=["ipo", "outside-radar"],
            related_holdings=[],
            source_item_ids=source_ids_by_ticker[OUTSIDE_RADAR_TICKER],
            freshness_score=35,
            initial_score=30,
            status="active",
        )
    )
    return sources, candidates
