from datetime import datetime, timezone
from enum import StrEnum
from pydantic import BaseModel, ConfigDict, Field, field_validator


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class Action(StrEnum):
    BUY = "buy"
    ADD = "add"
    HOLD = "hold"
    TRIM = "trim"
    SELL = "sell"
    WATCH = "watch"
    AVOID = "avoid"


class CandidateOrigin(StrEnum):
    PORTFOLIO = "portfolio"
    ADJACENT_THEME = "adjacent_theme"
    OUTSIDE_RADAR = "outside_radar"


class SourceType(StrEnum):
    MARKET = "market"
    COMPANY = "company"
    FILING = "filing"
    NEWS = "news"
    SOCIAL = "social"
    PRODUCT = "product"
    IPO = "ipo"
    MANUAL = "manual"


class BriefStatus(StrEnum):
    COMPLETE = "complete"
    EMPTY = "empty"
    ERROR = "error"


class Holding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str
    company_name: str
    asset_type: str
    shares: float | None = None
    current_value: float | None = None
    portfolio_weight: float | None = None
    avg_cost: float | None = None
    unrealized_gain_loss: float | None = None
    tags: list[str] = Field(default_factory=list)
    thesis_notes: str = ""
    data_source: str = "manual"
    updated_at: datetime = Field(default_factory=now_utc)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str]) -> list[str]:
        return [tag.strip().lower() for tag in value if tag.strip()]


class CapitalPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cash_available: float
    incoming_capital: float
    deployable_total: float
    reserved_cash: float
    max_single_position_weight: float = 20.0
    max_speculative_position_weight: float = 8.0
    created_at: datetime = Field(default_factory=now_utc)
    updated_at: datetime = Field(default_factory=now_utc)


class SourceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    url: str
    title: str
    publisher: str
    author: str | None = None
    published_at: datetime | None = None
    retrieved_at: datetime = Field(default_factory=now_utc)
    tickers: list[str] = Field(default_factory=list)
    themes: list[str] = Field(default_factory=list)
    source_type: SourceType
    credibility_score: int = Field(ge=0, le=100)
    novelty_score: int = Field(ge=0, le=100)
    raw_excerpt: str = ""
    summary: str = ""
    relevance_reason: str = ""


class CandidateIdea(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    ticker: str
    company_name: str
    origin: CandidateOrigin
    themes: list[str] = Field(default_factory=list)
    related_holdings: list[str] = Field(default_factory=list)
    source_item_ids: list[str] = Field(default_factory=list)
    freshness_score: int = Field(ge=0, le=100)
    initial_score: int = Field(ge=0, le=100)
    status: str

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, value: str) -> str:
        return value.strip().upper()


class ScoreBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str
    medium_term_thesis: int = Field(ge=0, le=100)
    short_term_timing: int = Field(ge=0, le=100)
    catalyst_strength: int = Field(ge=0, le=100)
    source_quality: int = Field(ge=0, le=100)
    novelty: int = Field(ge=0, le=100)
    valuation_sanity: int = Field(ge=0, le=100)
    portfolio_fit: int = Field(ge=0, le=100)
    concentration_risk: int = Field(ge=0, le=100)
    speculative_risk: int = Field(ge=0, le=100)
    missing_evidence_penalty: int = Field(ge=0, le=100)
    total_score: int = Field(ge=0, le=100)


class CommitteeReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    candidate_id: str
    bull_case: str
    bear_case: str
    allocator_view: str
    final_chair_view: str
    evidence_source_ids: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    confidence: int = Field(ge=0, le=100)
    created_at: datetime = Field(default_factory=now_utc)


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    ticker: str
    action: Action
    conviction: int = Field(ge=0, le=100)
    current_weight: float | None
    target_weight: float | None
    suggested_dollar_move: float
    staged_entry_plan: str
    main_reason: str
    main_risk: str
    best_counterargument: str
    catalyst_window: str
    source_item_ids: list[str] = Field(default_factory=list)
    committee_review_id: str


class PortfolioSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    holding_count: int
    known_current_value: float
    largest_holding: Holding | None
    tickers: list[str] = Field(default_factory=list)


class WeeklyBrief(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    generated_at: datetime = Field(default_factory=now_utc)
    portfolio_snapshot: PortfolioSnapshot
    capital_plan_snapshot: CapitalPlan
    source_item_ids: list[str] = Field(default_factory=list)
    candidate_ids: list[str] = Field(default_factory=list)
    committee_review_ids: list[str] = Field(default_factory=list)
    recommendation_ids: list[str] = Field(default_factory=list)
    summary: str
    status: BriefStatus
