from collections import defaultdict
from urllib.parse import quote_plus

from mi_platform.models import CandidateIdea, CandidateOrigin, Holding, SourceItem, SourceType


def _source_id(ticker: str, source_type: SourceType, suffix: str) -> str:
    return f"{ticker.lower()}-{source_type.value}-{suffix}"


def company_source(holding: Holding) -> SourceItem:
    query = quote_plus(f"{holding.company_name} investor relations")
    return SourceItem(
        id=_source_id(holding.ticker, SourceType.COMPANY, "ir-search"),
        url=f"https://www.google.com/search?q={query}",
        title=f"{holding.company_name} investor relations search",
        publisher="Public web search",
        tickers=[holding.ticker],
        themes=holding.tags,
        source_type=SourceType.COMPANY,
        credibility_score=65,
        novelty_score=25,
        summary=f"Company-facing source trail for {holding.company_name}.",
        relevance_reason="Grounds the thesis in company-provided material.",
    )


def social_source(holding: Holding) -> SourceItem:
    query = quote_plus(f"{holding.ticker} {holding.company_name}")
    return SourceItem(
        id=_source_id(holding.ticker, SourceType.SOCIAL, "hn-search"),
        url=f"https://hn.algolia.com/?q={query}",
        title=f"Hacker News discussion search for {holding.ticker}",
        publisher="Hacker News Algolia",
        tickers=[holding.ticker],
        themes=holding.tags,
        source_type=SourceType.SOCIAL,
        credibility_score=45,
        novelty_score=65,
        summary=f"Technical/operator community signal search for {holding.ticker}.",
        relevance_reason="Surfaces non-mainstream technical or product attention.",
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


def collect_sources(holdings: list[Holding]) -> tuple[list[SourceItem], list[CandidateIdea]]:
    sources: list[SourceItem] = []
    source_ids_by_ticker: dict[str, list[str]] = defaultdict(list)

    for holding in holdings:
        for source in (company_source(holding), social_source(holding), market_source(holding)):
            sources.append(source)
            source_ids_by_ticker[holding.ticker].append(source.id)

    candidates = [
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
        for holding in holdings
    ]
    return sources, candidates
