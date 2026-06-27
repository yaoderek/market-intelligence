### Task 2: Domain Models

**Files:**
- Create: `src/mi_platform/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Consumes: no project code.
- Produces: `Holding`, `CapitalPlan`, `SourceItem`, `CandidateIdea`, `ScoreBreakdown`, `CommitteeReview`, `Recommendation`, `WeeklyBrief`, and enum classes.

- [ ] **Step 1: Write the failing model tests**

Create `tests/test_models.py`:

```python
from mi_platform.models import (
    Action,
    CandidateIdea,
    CandidateOrigin,
    BriefStatus,
    CapitalPlan,
    PortfolioSnapshot,
    Holding,
    Recommendation,
    WeeklyBrief,
)


def test_holding_normalizes_ticker_and_tags() -> None:
    holding = Holding(
        ticker=" nvda ",
        company_name="Nvidia",
        asset_type="stock",
        shares=4.5,
        current_value=866.38,
        portfolio_weight=5.42,
        avg_cost=150.04,
        unrealized_gain_loss=191.20,
        tags=["AI", " Semis "],
        thesis_notes="",
        data_source="screenshot",
    )

    assert holding.ticker == "NVDA"
    assert holding.tags == ["ai", "semis"]


def test_recommendation_requires_supported_action() -> None:
    recommendation = Recommendation(
        ticker="NVDA",
        action=Action.ADD,
        conviction=82,
        current_weight=5.42,
        target_weight=8.0,
        suggested_dollar_move=650.0,
        staged_entry_plan="Buy half now and half after earnings volatility settles.",
        main_reason="High-quality AI infrastructure compounder.",
        main_risk="Valuation leaves little room for execution errors.",
        best_counterargument="Execution risk remains elevated while multiples stay rich.",
        catalyst_window="3-12 months",
        source_item_ids=["source-1"],
        committee_review_id="review-1",
    )

    assert recommendation.action is Action.ADD
    assert recommendation.conviction == 82
    assert (
        recommendation.best_counterargument
        == "Execution risk remains elevated while multiples stay rich."
    )


def test_portfolio_and_weekly_brief_use_strict_snapshots() -> None:
    snapshot = PortfolioSnapshot(
        holding_count=2,
        known_current_value=999.99,
        largest_holding=Holding(
            ticker="MRVL",
            company_name="Marvell",
            asset_type="stock",
            shares=10,
        ),
        tickers=["NVDA", "MRVL"],
    )
    brief = WeeklyBrief(
        id="brief-1",
        portfolio_snapshot=snapshot,
        capital_plan_snapshot=CapitalPlan(
            cash_available=100.0,
            incoming_capital=200.0,
            deployable_total=300.0,
            reserved_cash=0.0,
        ),
        source_item_ids=["source-1"],
        candidate_ids=["NVDA"],
        committee_review_ids=[],
        recommendation_ids=[],
        summary="Test brief status checks.",
        status=BriefStatus.COMPLETE,
    )

    assert brief.status is BriefStatus.COMPLETE
    assert brief.portfolio_snapshot.tickers == ["NVDA", "MRVL"]


def test_candidate_origin_is_explicit() -> None:
    candidate = CandidateIdea(
        id="NVDA",
        ticker="NVDA",
        company_name="Nvidia",
        origin=CandidateOrigin.PORTFOLIO,
        themes=["ai", "semis"],
        related_holdings=[],
        source_item_ids=[],
        freshness_score=50,
        initial_score=60,
        status="active",
    )

    assert candidate.origin is CandidateOrigin.PORTFOLIO
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_models.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform.models'`.

- [ ] **Step 3: Implement models**

Create `src/mi_platform/models.py`:

```python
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
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_models.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/mi_platform/models.py tests/test_models.py
git commit -m "feat: add market intelligence domain models"
```

---
