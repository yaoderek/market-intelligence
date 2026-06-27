# Market Intelligence Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a backend-first local market intelligence dashboard that generates weekly portfolio-aware allocation briefs with cited sources, conviction ranks, and adversarial committee analysis.

**Architecture:** Use a Python package with FastAPI for the local API/dashboard, Pydantic models for strict data contracts, SQLite for durable local storage, and JSON-compatible artifacts for brief snapshots. Keep the dashboard thin: it renders backend data and triggers brief generation, while portfolio loading, source collection, scoring, committee analysis, and allocation recommendations live in testable backend modules.

**Tech Stack:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Jinja2, httpx, openai Python SDK, pytest, Ruff, SQLite via the standard library.

## Global Constraints

- Original rough estimate: current investable assets are roughly `$16k` in stocks and about `$3k` liquid cash; expected incoming capital about `$20k`.
- Screenshot-seeded source-of-truth baseline:
  - Visible holdings current value (all captured rows): `$13,073.27`.
  - Money market cash: `$3,006.53`.
  - Total screenshot account value (holdings + cash): `$16,079.80`.
  - Incoming capital expectation: about `$20,000`.
- Portfolio row weights in the screenshot currently sum to `81.76%`, which is approximately consistent with the cash row around `18.70%` when recomputed from the visible total (`16,079.80`).
- The system should require minimal ongoing work from the user.
- V1 should use free or low-cost data sources first.
- The platform should be backend-first, with durable data contracts and reproducible brief artifacts.
- Manual generation comes first.
- The backend data model should allow a scheduler to run the same pipeline in the future without changing the brief format.
- Aggressive but bounded.
- Max single stock target around 15-20% of investable assets.
- Max speculative single-name target around 5-8% unless explicitly overridden by the user.
- Staged entries preferred for volatile names or uncertain timing.
- Medium-term thesis is primary: 3-12 month catalysts, business momentum, product cycles, estimate revisions, and valuation sanity.
- Short-term timing is secondary: 2-8 week momentum, news flow, entry risk, earnings timing, and catalyst proximity.
- Suggested allocation moves are allowed.
- Trim and sell recommendations are allowed.
- Conviction ranks are required.
- Recommendations must cite evidence and include the best counterargument.
- The system should explicitly say when it lacks enough evidence.
- Brokerage authentication, trade execution, daily alerting, tax-lot optimization, wash-sale logic, full portfolio accounting, paid market data subscriptions, mobile push notifications, fully autonomous buy/sell decisions, and regulated financial-advisor workflow are out of scope for V1.

---

## File Structure

Create this structure:

```text
market-intelligence/
  .env.example
  .gitignore
  pyproject.toml
  README.md
  data/
    portfolio_seed.json
  src/
    mi_platform/
      __init__.py
      api.py
      app.py
      briefs.py
      committee.py
      config.py
      models.py
      portfolio.py
      scoring.py
      sources.py
      store.py
      static/
        styles.css
      templates/
        index.html
        portfolio.html
  tests/
    test_api.py
    test_briefs.py
    test_committee.py
    test_config.py
    test_models.py
    test_portfolio.py
    test_scoring.py
    test_sources.py
    test_store.py
```

Responsibility map:

- `config.py`: environment and filesystem paths.
- `models.py`: all JSON-compatible domain contracts.
- `portfolio.py`: seed loading, portfolio snapshots, capital plan math.
- `store.py`: SQLite persistence for holdings, sources, committee reviews, recommendations, and weekly briefs.
- `sources.py`: connector protocol and free/low-cost source collection.
- `scoring.py`: candidate scoring, guardrail checks, and allocation proposal helpers.
- `committee.py`: deterministic offline committee plus optional OpenAI-backed committee adapter.
- `briefs.py`: orchestration for a full generate-brief run.
- `api.py`: FastAPI app, JSON endpoints, and server-rendered dashboard routes.
- `app.py`: Uvicorn entrypoint.
- `templates/` and `static/`: thin local dashboard views.

---

### Task 1: Project Scaffold And Settings

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `README.md`
- Create: `src/mi_platform/__init__.py`
- Create: `src/mi_platform/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Consumes: no project code.
- Produces: `Settings`, `get_settings()`, `Settings.ensure_directories()`.

- [ ] **Step 1: Write the failing settings test**

Create `tests/test_config.py`:

```python
from pathlib import Path

from mi_platform.config import Settings


def test_settings_creates_data_directories(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", database_path=tmp_path / "data" / "app.db")

    settings.ensure_directories()

    assert settings.data_dir.exists()
    assert settings.database_path.parent.exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform'`.

- [ ] **Step 3: Add project metadata and settings implementation**

Create `.gitignore`:

```gitignore
.venv/
__pycache__/
.pytest_cache/
.ruff_cache/
.env
.env.*
!.env.example
data/runtime/
```

Create `.env.example`:

```dotenv
MI_USE_OPENAI_COMMITTEE=false
MI_OPENAI_API_KEY=
MI_OPENAI_MODEL=gpt-5.5
```

Create `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=69", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "market-intelligence"
version = "0.1.0"
description = "Local market intelligence dashboard for portfolio-aware investment briefs."
requires-python = ">=3.11"
dependencies = [
  "fastapi>=0.115",
  "httpx>=0.27",
  "jinja2>=3.1",
  "openai>=2.0",
  "pydantic>=2.8",
  "pydantic-settings>=2.4",
  "python-multipart>=0.0.9",
  "uvicorn[standard]>=0.30"
]

[project.optional-dependencies]
dev = [
  "pytest>=8.2",
  "ruff>=0.5"
]

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
mi_platform = ["templates/*.html", "static/*.css"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
```

Create `src/mi_platform/__init__.py`:

```python
"""Market intelligence dashboard backend."""

__all__ = ["__version__"]

__version__ = "0.1.0"
```

Create `src/mi_platform/config.py`:

```python
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MI_", env_file=".env", extra="ignore")

    data_dir: Path = Field(default=Path("data/runtime"))
    database_path: Path = Field(default=Path("data/runtime/market_intelligence.db"))
    openai_api_key: str | None = Field(default=None)
    openai_model: str = Field(default="gpt-5.5")
    use_openai_committee: bool = Field(default=False)

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
```

Create `README.md`:

````markdown
# Market Intelligence

Local backend-first dashboard for weekly portfolio-aware investment intelligence briefs.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```
````

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add .gitignore .env.example pyproject.toml README.md src/mi_platform/__init__.py src/mi_platform/config.py tests/test_config.py
git commit -m "feat: scaffold market intelligence backend"
```

---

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
        id="rec-nvda-1",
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

### Task 3: Portfolio Seed And Snapshot Loader

**Files:**
- Create: `data/portfolio_seed.json`
- Create: `src/mi_platform/portfolio.py`
- Test: `tests/test_portfolio.py`

**Interfaces:**
- Consumes: `Holding`, `CapitalPlan`.
- Produces: `load_seed_holdings(path: Path) -> list[Holding]`, `default_capital_plan() -> CapitalPlan`, `portfolio_snapshot(holdings: list[Holding]) -> PortfolioSnapshot`.

- [ ] **Step 1: Write the failing portfolio tests**

Create `tests/test_portfolio.py`:

```python
from pathlib import Path
from datetime import datetime, timezone

from mi_platform.portfolio import default_capital_plan, load_seed_holdings, portfolio_snapshot


def test_load_seed_holdings_contains_screenshot_portfolio() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    tickers = {holding.ticker for holding in holdings}

    assert "NVDA" in tickers
    assert "MRVL" in tickers
    assert "VCX" in tickers
    assert len(holdings) == 26


def test_default_capital_plan_matches_user_cash() -> None:
    plan = default_capital_plan()

    assert plan.cash_available == 3006.53
    assert plan.incoming_capital == 20000.0
    assert plan.deployable_total == 23006.53
    assert plan.max_single_position_weight == 20.0
    assert plan.max_speculative_position_weight == 8.0


def test_portfolio_snapshot_totals_known_values() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    snapshot = portfolio_snapshot(holdings)

    assert snapshot.holding_count == 26
    assert snapshot.known_current_value == 13073.27
    assert snapshot.largest_holding is not None
    assert snapshot.largest_holding.ticker == "MRVL"


def test_seed_and_default_data_have_stable_timestamps() -> None:
    first = load_seed_holdings(Path("data/portfolio_seed.json"))
    second = load_seed_holdings(Path("data/portfolio_seed.json"))
    plan_a = default_capital_plan()
    plan_b = default_capital_plan()

    seed_updated_at = datetime(2026, 6, 26, tzinfo=timezone.utc)

    assert all(holding.updated_at == seed_updated_at for holding in first)
    assert [holding.updated_at for holding in first] == [holding.updated_at for holding in second]
    assert plan_a.created_at == seed_updated_at
    assert plan_a.updated_at == seed_updated_at
    assert plan_a == plan_b


def test_seed_baseline_totals_match_screenshot_account_value() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    snapshot = portfolio_snapshot(holdings)
    plan = default_capital_plan()
    total_account_value = snapshot.known_current_value + plan.cash_available
    holdings_weight_pct = round(sum((holding.portfolio_weight or 0) for holding in holdings), 2)
    cash_weight_pct = round((plan.cash_available / total_account_value) * 100, 2)

    assert round(total_account_value, 2) == 16079.8
    assert holdings_weight_pct == 81.76
    assert 18.6 <= cash_weight_pct <= 18.8
    assert abs((holdings_weight_pct + cash_weight_pct) - 100.0) <= 0.5


def test_portfolio_snapshot_empty_holdings_safe() -> None:
    snapshot = portfolio_snapshot([])

    assert snapshot.holding_count == 0
    assert snapshot.known_current_value == 0
    assert snapshot.largest_holding is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_portfolio.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform.portfolio'`.

- [ ] **Step 3: Add seed data and loader**

Create `data/portfolio_seed.json` with these exact objects:

```json
[
  {"ticker":"MRVL","company_name":"Marvell Technology","asset_type":"stock","shares":8,"current_value":2134.16,"portfolio_weight":13.35,"avg_cost":282.26,"unrealized_gain_loss":-123.91,"tags":["ai","semis"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"ALAB","company_name":"Astera Labs","asset_type":"stock","shares":2.443,"current_value":957.02,"portfolio_weight":5.98,"avg_cost":107.46,"unrealized_gain_loss":694.50,"tags":["ai","semis","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"NVDA","company_name":"Nvidia","asset_type":"stock","shares":4.5,"current_value":866.38,"portfolio_weight":5.42,"avg_cost":150.04,"unrealized_gain_loss":191.20,"tags":["ai","semis","mega-cap"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"SERV","company_name":"Serve Robotics","asset_type":"stock","shares":140,"current_value":841.40,"portfolio_weight":5.26,"avg_cost":8.38,"unrealized_gain_loss":-331.61,"tags":["robotics","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"NBIS","company_name":"Nebius Group","asset_type":"stock","shares":3,"current_value":720.90,"portfolio_weight":4.51,"avg_cost":172.83,"unrealized_gain_loss":202.42,"tags":["ai","cloud","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"NU","company_name":"Nu Holdings","asset_type":"stock","shares":50,"current_value":658.50,"portfolio_weight":4.12,"avg_cost":12.84,"unrealized_gain_loss":16.75,"tags":["fintech"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"MU","company_name":"Micron Technology","asset_type":"stock","shares":0.548,"current_value":620.51,"portfolio_weight":3.88,"avg_cost":189.40,"unrealized_gain_loss":516.72,"tags":["ai","semis","memory"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"SPCX","company_name":"SPAC and New Issue ETF","asset_type":"etf","shares":4,"current_value":612.92,"portfolio_weight":3.83,"avg_cost":186.16,"unrealized_gain_loss":-131.72,"tags":["etf","new-issues","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"LLY","company_name":"Eli Lilly","asset_type":"stock","shares":0.5,"current_value":604.06,"portfolio_weight":3.78,"avg_cost":920.54,"unrealized_gain_loss":143.79,"tags":["biotech","pharma"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"AVGO","company_name":"Broadcom","asset_type":"stock","shares":1.5,"current_value":547.53,"portfolio_weight":3.42,"avg_cost":380.58,"unrealized_gain_loss":-23.34,"tags":["ai","semis","mega-cap"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"GOOGL","company_name":"Alphabet","asset_type":"stock","shares":1.5,"current_value":506.08,"portfolio_weight":3.16,"avg_cost":301.30,"unrealized_gain_loss":54.13,"tags":["ai","mega-cap","software"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"RDDT","company_name":"Reddit","asset_type":"stock","shares":2.834,"current_value":473.10,"portfolio_weight":2.96,"avg_cost":168.85,"unrealized_gain_loss":-5.43,"tags":["social","ai","consumer"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"META","company_name":"Meta Platforms","asset_type":"stock","shares":0.85,"current_value":467.71,"portfolio_weight":2.92,"avg_cost":632.42,"unrealized_gain_loss":-69.85,"tags":["ai","mega-cap","social"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"VGT","company_name":"Vanguard Information Technology ETF","asset_type":"etf","shares":4,"current_value":455.44,"portfolio_weight":2.85,"avg_cost":90.69,"unrealized_gain_loss":92.68,"tags":["etf","technology"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"RKLB","company_name":"Rocket Lab","asset_type":"stock","shares":5.338,"current_value":451.27,"portfolio_weight":2.82,"avg_cost":58.12,"unrealized_gain_loss":141.03,"tags":["space","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"IONQ","company_name":"IonQ","asset_type":"stock","shares":8,"current_value":394.48,"portfolio_weight":2.47,"avg_cost":68.73,"unrealized_gain_loss":-155.34,"tags":["quantum","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"ASTS","company_name":"AST SpaceMobile","asset_type":"stock","shares":4,"current_value":285.80,"portfolio_weight":1.79,"avg_cost":55.93,"unrealized_gain_loss":62.08,"tags":["space","telecom","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"CRM","company_name":"Salesforce","asset_type":"stock","shares":1.5,"current_value":237.55,"portfolio_weight":1.49,"avg_cost":244.29,"unrealized_gain_loss":-128.88,"tags":["software","ai"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"AXON","company_name":"Axon Enterprise","asset_type":"stock","shares":0.505,"current_value":234.73,"portfolio_weight":1.47,"avg_cost":585.05,"unrealized_gain_loss":-60.72,"tags":["software","defense"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"AMZN","company_name":"Amazon","asset_type":"stock","shares":1,"current_value":232.69,"portfolio_weight":1.46,"avg_cost":205.74,"unrealized_gain_loss":26.95,"tags":["ai","mega-cap","cloud"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"OKLO","company_name":"Oklo","asset_type":"stock","shares":4,"current_value":200.00,"portfolio_weight":1.25,"avg_cost":70.23,"unrealized_gain_loss":-80.92,"tags":["nuclear","energy","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"CRWV","company_name":"CoreWeave","asset_type":"stock","shares":2,"current_value":193.16,"portfolio_weight":1.21,"avg_cost":91.92,"unrealized_gain_loss":9.32,"tags":["ai","cloud","speculative"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"SPY","company_name":"SPDR S&P 500 ETF","asset_type":"etf","shares":0.167,"current_value":121.74,"portfolio_weight":0.76,"avg_cost":590.78,"unrealized_gain_loss":23.08,"tags":["etf","core"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"SPOT","company_name":"Spotify","asset_type":"stock","shares":0.201,"current_value":92.46,"portfolio_weight":0.58,"avg_cost":619.90,"unrealized_gain_loss":-32.14,"tags":["consumer","software"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"SFM","company_name":"Sprouts Farmers Market","asset_type":"stock","shares":1,"current_value":82.14,"portfolio_weight":0.51,"avg_cost":175.00,"unrealized_gain_loss":-92.86,"tags":["consumer"],"thesis_notes":"","data_source":"screenshot"},
  {"ticker":"VCX","company_name":"Fundrise Innovation Fund","asset_type":"fund","shares":1,"current_value":81.54,"portfolio_weight":0.51,"avg_cost":116.15,"unrealized_gain_loss":-34.61,"tags":["private-markets","speculative"],"thesis_notes":"","data_source":"screenshot"}
]
```

Create `src/mi_platform/portfolio.py`:

```python
import json
from datetime import datetime, timezone
from pathlib import Path
from mi_platform.models import CapitalPlan, Holding, PortfolioSnapshot


SEED_UPDATED_AT = datetime(2026, 6, 26, tzinfo=timezone.utc)

def load_seed_holdings(path: Path) -> list[Holding]:
    payload = json.loads(path.read_text())
    normalized_payload = [
        {**item, "updated_at": SEED_UPDATED_AT} if "updated_at" not in item else item
        for item in payload
    ]
    return [Holding.model_validate(item) for item in normalized_payload]


def default_capital_plan() -> CapitalPlan:
    cash_available = 3006.53
    incoming_capital = 20000.0
    return CapitalPlan(
        cash_available=cash_available,
        incoming_capital=incoming_capital,
        deployable_total=round(cash_available + incoming_capital, 2),
        reserved_cash=0.0,
        max_single_position_weight=20.0,
        max_speculative_position_weight=8.0,
        created_at=SEED_UPDATED_AT,
        updated_at=SEED_UPDATED_AT,
    )


def portfolio_snapshot(holdings: list[Holding]) -> PortfolioSnapshot:
    known_holdings = [holding for holding in holdings if holding.current_value is not None]
    known_current_value = round(sum(holding.current_value or 0 for holding in known_holdings), 2)
    largest = max(known_holdings, key=lambda holding: holding.current_value or 0) if known_holdings else None
    return PortfolioSnapshot(
        holding_count=len(holdings),
        known_current_value=known_current_value,
        largest_holding=largest,
        tickers=[holding.ticker for holding in holdings],
    )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_portfolio.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add data/portfolio_seed.json src/mi_platform/portfolio.py tests/test_portfolio.py
git commit -m "feat: seed manual portfolio"
```

---

### Task 4: SQLite Store For Durable Artifacts

**Files:**
- Create: `src/mi_platform/store.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Consumes: domain models from `models.py`.
- Produces: `MarketStore` with `initialize()`, `save_holdings()`, `list_holdings()`, `save_sources()`, `list_sources()`, `save_committee_reviews()`, `save_recommendations()`, `save_weekly_brief()`, `latest_weekly_brief()`, and `list_weekly_briefs()`.

- [ ] **Step 1: Write the failing store tests**

Create `tests/test_store.py`:

```python
from pathlib import Path

from mi_platform.models import (
    Action,
    BriefStatus,
    Holding,
    PortfolioSnapshot,
    Recommendation,
    SourceItem,
    SourceType,
    WeeklyBrief,
    CapitalPlan,
)
from mi_platform.portfolio import load_seed_holdings
from mi_platform.store import MarketStore


def test_store_round_trips_holdings(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    store.initialize()
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))

    store.save_holdings(holdings)

    assert len(store.list_holdings()) == 26
    assert store.list_holdings()[0].ticker == "MRVL"


def test_store_round_trips_brief(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "test.db")
    store.initialize()
    source = SourceItem(
        id="source-1",
        url="https://example.com/nvda",
        title="Nvidia source",
        publisher="Example",
        source_type=SourceType.NEWS,
        credibility_score=70,
        novelty_score=40,
        tickers=["NVDA"],
        relevance_reason="Test source.",
    )
    recommendation = Recommendation(
        id="rec-nvda-1",
        ticker="NVDA",
        action=Action.ADD,
        conviction=80,
        current_weight=5.42,
        target_weight=8.0,
        suggested_dollar_move=650,
        staged_entry_plan="Buy in two equal tranches.",
        main_reason="Strong AI infrastructure fit.",
        main_risk="Valuation risk.",
        best_counterargument="Execution still uncertain.",
        catalyst_window="3-12 months",
        source_item_ids=["source-1"],
        committee_review_id="review-1",
    )
    brief = WeeklyBrief(
        id="brief-1",
        portfolio_snapshot=PortfolioSnapshot(
            holding_count=1,
            known_current_value=866.38,
            largest_holding=Holding(
                ticker="NVDA",
                company_name="Nvidia",
                asset_type="stock",
                current_value=866.38,
                shares=4.5,
            ),
            tickers=["NVDA"],
        ),
        capital_plan_snapshot=CapitalPlan(
            cash_available=100.0,
            incoming_capital=200.0,
            deployable_total=300.0,
            reserved_cash=0.0,
        ),
        source_item_ids=["source-1"],
        candidate_ids=["NVDA"],
        committee_review_ids=["review-1"],
        recommendation_ids=["rec-nvda-1"],
        summary="Test brief.",
        status=BriefStatus.COMPLETE,
    )

    store.save_sources([source])
    store.save_recommendations([recommendation])
    store.save_weekly_brief(brief)

    assert store.latest_weekly_brief().id == "brief-1"
    assert store.list_sources()[0].id == "source-1"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_store.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform.store'`.

- [ ] **Step 3: Implement SQLite store**

Create `src/mi_platform/store.py`:

```python
import json
import sqlite3
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from mi_platform.models import CommitteeReview, Holding, Recommendation, SourceItem, WeeklyBrief

ModelT = TypeVar("ModelT", bound=BaseModel)


class MarketStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                create table if not exists holdings (
                    ticker text primary key,
                    payload text not null,
                    updated_at text not null,
                    sort_order integer not null
                );
                create table if not exists sources (
                    id text primary key,
                    payload text not null,
                    retrieved_at text not null
                );
                create table if not exists committee_reviews (
                    id text primary key,
                    payload text not null,
                    created_at text not null
                );
                create table if not exists recommendations (
                    id text primary key,
                    ticker text not null,
                    payload text not null
                );
                create table if not exists weekly_briefs (
                    id text primary key,
                    payload text not null,
                    generated_at text not null
                );
                """
            )

    @staticmethod
    def _dump(model: BaseModel) -> str:
        return model.model_dump_json()

    @staticmethod
    def _load(model_type: type[ModelT], payload: str) -> ModelT:
        return model_type.model_validate(json.loads(payload))

    def save_holdings(self, holdings: list[Holding]) -> None:
        with self.connect() as connection:
            values = [
                (item.ticker, self._dump(item), item.updated_at.isoformat(), sort_order)
                for sort_order, item in enumerate(holdings)
            ]
            connection.executemany(
                "insert or replace into holdings (ticker, payload, updated_at, sort_order) values (?, ?, ?, ?)",
                values,
            )

    def list_holdings(self) -> list[Holding]:
        with self.connect() as connection:
            rows = connection.execute(
                "select payload from holdings order by sort_order asc, ticker asc"
            ).fetchall()
        return [self._load(Holding, row["payload"]) for row in rows]

    def save_sources(self, sources: list[SourceItem]) -> None:
        with self.connect() as connection:
            connection.executemany(
                "insert or replace into sources (id, payload, retrieved_at) values (?, ?, ?)",
                [(item.id, self._dump(item), item.retrieved_at.isoformat()) for item in sources],
            )

    def list_sources(self) -> list[SourceItem]:
        with self.connect() as connection:
            rows = connection.execute("select payload from sources order by retrieved_at desc, id desc").fetchall()
        return [self._load(SourceItem, row["payload"]) for row in rows]

    def save_committee_reviews(self, reviews: list[CommitteeReview]) -> None:
        with self.connect() as connection:
            connection.executemany(
                "insert or replace into committee_reviews (id, payload, created_at) values (?, ?, ?)",
                [(item.id, self._dump(item), item.created_at.isoformat()) for item in reviews],
            )

    def save_recommendations(self, recommendations: list[Recommendation]) -> None:
        with self.connect() as connection:
                connection.executemany(
                "insert or replace into recommendations (id, ticker, payload) values (?, ?, ?)",
                [(item.id, item.ticker, self._dump(item)) for item in recommendations],
            )

    def list_recommendations(self) -> list[Recommendation]:
        with self.connect() as connection:
            rows = connection.execute(
                "select payload from recommendations order by ticker asc, id asc"
            ).fetchall()
        return [self._load(Recommendation, row["payload"]) for row in rows]

    def save_weekly_brief(self, brief: WeeklyBrief) -> None:
        with self.connect() as connection:
            connection.execute(
                "insert or replace into weekly_briefs (id, payload, generated_at) values (?, ?, ?)",
                (brief.id, self._dump(brief), brief.generated_at.isoformat()),
            )

    def latest_weekly_brief(self) -> WeeklyBrief | None:
        with self.connect() as connection:
            row = connection.execute(
                "select payload from weekly_briefs order by generated_at desc, id desc limit 1"
            ).fetchone()
        return None if row is None else self._load(WeeklyBrief, row["payload"])

    def list_weekly_briefs(self) -> list[WeeklyBrief]:
        with self.connect() as connection:
            rows = connection.execute("select payload from weekly_briefs order by generated_at desc, id desc").fetchall()
        return [self._load(WeeklyBrief, row["payload"]) for row in rows]
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_store.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/mi_platform/store.py tests/test_store.py
git commit -m "feat: persist market intelligence artifacts"
```

---

### Task 5: Source Collection And Candidate Generation

**Files:**
- Create: `src/mi_platform/sources.py`
- Test: `tests/test_sources.py`

**Interfaces:**
- Consumes: `Holding`, `SourceItem`, `CandidateIdea`.
- Produces: `collect_sources(holdings: list[Holding]) -> tuple[list[SourceItem], list[CandidateIdea]]`.

- [ ] **Step 1: Write failing source tests**

Create `tests/test_sources.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_sources.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform.sources'`.

- [ ] **Step 3: Implement deterministic free/low-cost source collector**

Create `src/mi_platform/sources.py`:

```python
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
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_sources.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/mi_platform/sources.py tests/test_sources.py
git commit -m "feat: collect traceable public source items"
```

---

### Task 6: Scoring And Allocation Guardrails

**Files:**
- Create: `src/mi_platform/scoring.py`
- Test: `tests/test_scoring.py`

**Interfaces:**
- Consumes: `CandidateIdea`, `Holding`, `CapitalPlan`, `SourceItem`.
- Produces: `score_candidate(...) -> ScoreBreakdown`, `recommend_action(...) -> Recommendation`.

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

    recommendation = recommend_action(candidate, serv, score, default_capital_plan(), "review-serv")

    assert recommendation.action in {Action.HOLD, Action.TRIM, Action.SELL, Action.WATCH}
    assert recommendation.target_weight <= 8.0


def test_recommendation_can_add_high_quality_core_holding() -> None:
    holdings = load_seed_holdings(Path("data/portfolio_seed.json"))
    source_items, candidates = collect_sources(holdings)
    nvda = next(holding for holding in holdings if holding.ticker == "NVDA")
    candidate = next(item for item in candidates if item.ticker == "NVDA")
    score = score_candidate(candidate, nvda, source_items)

    recommendation = recommend_action(candidate, nvda, score, default_capital_plan(), "review-nvda")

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

### Task 7: Adversarial Committee Engine

**Files:**
- Create: `src/mi_platform/committee.py`
- Test: `tests/test_committee.py`

**Interfaces:**
- Consumes: `CandidateIdea`, `ScoreBreakdown`, `SourceItem`.
- Produces: `CommitteeClient`, `DeterministicCommitteeClient`, `OpenAICommitteeClient`, `build_committee_client(...)`.

OpenAI docs check: current official docs show `client.responses.create(...)` for text generation and `text={"format": {"type": "json_schema", "strict": true, "schema": ...}}` for Responses API structured outputs. Use `OPENAI_MODEL` through settings and keep deterministic committee mode as the default for tests and no-key local runs.

- [ ] **Step 1: Write failing committee tests**

Create `tests/test_committee.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_committee.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform.committee'`.

- [ ] **Step 3: Implement deterministic and OpenAI committee clients**

Create `src/mi_platform/committee.py`:

```python
import json
from typing import Protocol

from mi_platform.models import CandidateIdea, CommitteeReview, ScoreBreakdown, SourceItem


class CommitteeClient(Protocol):
    def review(
        self,
        candidate: CandidateIdea,
        score: ScoreBreakdown,
        sources: list[SourceItem],
    ) -> CommitteeReview:
        raise NotImplementedError


def _evidence(candidate: CandidateIdea, sources: list[SourceItem]) -> list[SourceItem]:
    ids = set(candidate.source_item_ids)
    return [source for source in sources if source.id in ids]


class DeterministicCommitteeClient:
    def review(
        self,
        candidate: CandidateIdea,
        score: ScoreBreakdown,
        sources: list[SourceItem],
    ) -> CommitteeReview:
        evidence = _evidence(candidate, sources)
        evidence_ids = [source.id for source in evidence[:3]]
        missing = []
        if not evidence:
            missing.append("No stored source evidence is attached to this candidate.")
        if score.valuation_sanity < 50:
            missing.append("Needs deeper valuation work before increasing allocation.")
        if score.catalyst_strength < 55:
            missing.append("Needs a clearer dated catalyst.")

        return CommitteeReview(
            id=f"review-{candidate.ticker.lower()}",
            candidate_id=candidate.id,
            bull_case=(
                f"Bull analyst: {candidate.ticker} fits themes {', '.join(candidate.themes)} "
                f"with total score {score.total_score}/100 and source quality {score.source_quality}/100."
            ),
            bear_case=(
                f"Bear analyst: the weakest points are valuation sanity {score.valuation_sanity}/100, "
                f"speculative risk {score.speculative_risk}/100, and concentration risk {score.concentration_risk}/100."
            ),
            allocator_view=(
                f"Portfolio allocator: size this according to conviction {score.total_score}/100 while respecting "
                "single-name and speculative caps."
            ),
            final_chair_view=(
                f"Final chair: use the score as a guardrail, require citations, and prefer staged entries "
                f"for adds to {candidate.ticker}."
            ),
            evidence_source_ids=evidence_ids,
            missing_evidence=missing,
            confidence=score.total_score,
        )


class OpenAICommitteeClient:
    def __init__(self, api_key: str, model: str) -> None:
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        self.model = model

    def review(
        self,
        candidate: CandidateIdea,
        score: ScoreBreakdown,
        sources: list[SourceItem],
    ) -> CommitteeReview:
        evidence = _evidence(candidate, sources)
        schema = CommitteeReview.model_json_schema()
        response = self.client.responses.create(
            model=self.model,
            reasoning={"effort": "low"},
            input=[
                {
                    "role": "developer",
                    "content": (
                        "You are an adversarial investment committee. Return only structured JSON. "
                        "This is decision support, not autonomous trading."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "candidate": candidate.model_dump(mode="json"),
                            "score": score.model_dump(mode="json"),
                            "sources": [source.model_dump(mode="json") for source in evidence],
                        }
                    ),
                },
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "committee_review",
                    "schema": schema,
                    "strict": True,
                }
            },
        )
        return CommitteeReview.model_validate_json(response.output_text)


def build_committee_client(
    use_openai_committee: bool,
    openai_api_key: str | None,
    openai_model: str,
) -> CommitteeClient:
    if use_openai_committee and openai_api_key:
        return OpenAICommitteeClient(api_key=openai_api_key, model=openai_model)
    return DeterministicCommitteeClient()
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_committee.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/mi_platform/committee.py tests/test_committee.py
git commit -m "feat: add adversarial committee engine"
```

---

### Task 8: Brief Generation Orchestrator

**Files:**
- Create: `src/mi_platform/briefs.py`
- Test: `tests/test_briefs.py`

**Interfaces:**
- Consumes: `MarketStore`, `collect_sources`, `score_candidate`, `recommend_action`, `CommitteeClient`.
- Produces: `BriefGenerator.generate() -> WeeklyBrief`.

- [ ] **Step 1: Write failing brief tests**

Create `tests/test_briefs.py`:

```python
from pathlib import Path

from mi_platform.briefs import BriefGenerator
from mi_platform.committee import DeterministicCommitteeClient
from mi_platform.portfolio import default_capital_plan, load_seed_holdings
from mi_platform.store import MarketStore
from mi_platform.models import BriefStatus


def test_generate_brief_persists_artifacts(tmp_path: Path) -> None:
    store = MarketStore(tmp_path / "brief.db")
    store.initialize()
    generator = BriefGenerator(
        store=store,
        holdings=load_seed_holdings(Path("data/portfolio_seed.json")),
        capital_plan=default_capital_plan(),
        committee_client=DeterministicCommitteeClient(),
    )

    brief = generator.generate()

    assert brief.status == BriefStatus.COMPLETE
    assert brief.recommendation_ids
    assert store.latest_weekly_brief().id == brief.id
    assert store.list_sources()
    assert store.list_recommendations()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_briefs.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform.briefs'`.

- [ ] **Step 3: Implement brief generation**

Create `src/mi_platform/briefs.py`:

```python
from dataclasses import dataclass
from uuid import uuid4

from mi_platform.committee import CommitteeClient
from mi_platform.models import BriefStatus, CapitalPlan, Holding, WeeklyBrief
from mi_platform.portfolio import portfolio_snapshot
from mi_platform.scoring import recommend_action, score_candidate
from mi_platform.sources import collect_sources
from mi_platform.store import MarketStore


@dataclass
class BriefGenerator:
    store: MarketStore
    holdings: list[Holding]
    capital_plan: CapitalPlan
    committee_client: CommitteeClient

    def generate(self) -> WeeklyBrief:
        self.store.save_holdings(self.holdings)
        sources, candidates = collect_sources(self.holdings)
        self.store.save_sources(sources)
        holdings_by_ticker = {holding.ticker: holding for holding in self.holdings}

        reviews = []
        recommendations = []
        for candidate in candidates:
            holding = holdings_by_ticker.get(candidate.ticker)
            score = score_candidate(candidate, holding, sources)
            review = self.committee_client.review(candidate, score, sources)
            reviews.append(review)
            recommendations.append(
                recommend_action(candidate, holding, score, self.capital_plan, review.id)
            )

        self.store.save_committee_reviews(reviews)
        self.store.save_recommendations(recommendations)

        action_counts: dict[str, int] = {}
        for recommendation in recommendations:
            action_counts[recommendation.action.value] = action_counts.get(recommendation.action.value, 0) + 1

        brief = WeeklyBrief(
            id=f"brief-{uuid4().hex[:12]}",
            portfolio_snapshot=portfolio_snapshot(self.holdings),
            capital_plan_snapshot=self.capital_plan,
            source_item_ids=[source.id for source in sources],
            candidate_ids=[candidate.id for candidate in candidates],
            committee_review_ids=[review.id for review in reviews],
            recommendation_ids=[recommendation.id for recommendation in recommendations],
            summary=(
                f"Generated {len(recommendations)} recommendations across "
                f"{len(self.holdings)} holdings. Action mix: {action_counts}."
            ),
            status=BriefStatus.COMPLETE,
        )
        self.store.save_weekly_brief(brief)
        return brief
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_briefs.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/mi_platform/briefs.py tests/test_briefs.py
git commit -m "feat: generate durable weekly briefs"
```

---

### Task 9: FastAPI JSON API

**Files:**
- Create: `src/mi_platform/api.py`
- Create: `src/mi_platform/app.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `Settings`, `MarketStore`, `BriefGenerator`.
- Produces: `create_app(settings: Settings | None = None) -> FastAPI`, `main() -> None`.

- [ ] **Step 1: Write failing API tests**

Create `tests/test_api.py`:

```python
from pathlib import Path

from fastapi.testclient import TestClient

from mi_platform.api import create_app
from mi_platform.config import Settings
from mi_platform.models import BriefStatus


def test_api_generates_and_returns_latest_brief(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path, database_path=tmp_path / "app.db")
    app = create_app(settings)
    client = TestClient(app)

    response = client.post("/api/briefs/generate")
    assert response.status_code == 200
    generated = response.json()
    assert generated["status"] == BriefStatus.COMPLETE.value

    latest = client.get("/api/briefs/latest")
    assert latest.status_code == 200
    assert latest.json()["id"] == generated["id"]


def test_api_returns_portfolio() -> None:
    app = create_app()
    client = TestClient(app)

    response = client.get("/api/portfolio")

    assert response.status_code == 200
    assert response.json()["holding_count"] == 26
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_api.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'mi_platform.api'`.

- [ ] **Step 3: Implement API app**

Create `src/mi_platform/api.py`:

```python
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from mi_platform.briefs import BriefGenerator
from mi_platform.committee import build_committee_client
from mi_platform.config import Settings, get_settings
from mi_platform.portfolio import default_capital_plan, load_seed_holdings, portfolio_snapshot
from mi_platform.store import MarketStore

PACKAGE_DIR = Path(__file__).parent


def create_app(settings: Settings | None = None) -> FastAPI:
    active_settings = settings or get_settings()
    active_settings.ensure_directories()
    store = MarketStore(active_settings.database_path)
    store.initialize()

    app = FastAPI(title="Market Intelligence")
    app.state.settings = active_settings
    app.state.store = store
    app.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")
    templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")

    def seed_holdings():
        return load_seed_holdings(Path("data/portfolio_seed.json"))

    @app.get("/api/portfolio")
    def api_portfolio() -> dict:
        holdings = store.list_holdings() or seed_holdings()
        return portfolio_snapshot(holdings)

    @app.post("/api/briefs/generate")
    def api_generate_brief() -> dict:
        committee_client = build_committee_client(
            active_settings.use_openai_committee,
            active_settings.openai_api_key,
            active_settings.openai_model,
        )
        generator = BriefGenerator(
            store=store,
            holdings=store.list_holdings() or seed_holdings(),
            capital_plan=default_capital_plan(),
            committee_client=committee_client,
        )
        return generator.generate().model_dump(mode="json")

    @app.get("/api/briefs/latest")
    def api_latest_brief() -> dict:
        brief = store.latest_weekly_brief()
        if brief is None:
            return {"status": "empty", "summary": "No brief has been generated yet."}
        return brief.model_dump(mode="json")

    @app.get("/api/briefs")
    def api_list_briefs() -> list[dict]:
        return [brief.model_dump(mode="json") for brief in store.list_weekly_briefs()]

    @app.get("/", response_class=HTMLResponse)
    def dashboard(request: Request) -> HTMLResponse:
        brief = store.latest_weekly_brief()
        recommendations = store.list_recommendations()
        return templates.TemplateResponse(
            request,
            "index.html",
            {"brief": brief, "recommendations": recommendations},
        )

    @app.get("/portfolio", response_class=HTMLResponse)
    def portfolio_page(request: Request) -> HTMLResponse:
        holdings = store.list_holdings() or seed_holdings()
        return templates.TemplateResponse(request, "portfolio.html", {"holdings": holdings})

    return app
```

Create `src/mi_platform/app.py`:

```python
import uvicorn

from mi_platform.api import create_app


def main() -> None:
    uvicorn.run(create_app(), host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Add console script entrypoint now that app module exists**

Update `pyproject.toml`:

```toml
[project.scripts]
market-intel = "mi_platform.app:main"
```

- [ ] **Step 5: Add temporary templates so API app can mount**

Create `src/mi_platform/templates/index.html`:

```html
<!doctype html>
<html lang="en">
  <head><title>Market Intelligence</title></head>
  <body><main><h1>Market Intelligence</h1></main></body>
</html>
```

Create `src/mi_platform/templates/portfolio.html`:

```html
<!doctype html>
<html lang="en">
  <head><title>Portfolio</title></head>
  <body><main><h1>Portfolio</h1></main></body>
</html>
```

Create `src/mi_platform/static/styles.css`:

```css
body {
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}
```

- [ ] **Step 6: Run tests**

Run: `pytest tests/test_api.py -v`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/mi_platform/api.py src/mi_platform/app.py pyproject.toml src/mi_platform/templates/index.html src/mi_platform/templates/portfolio.html src/mi_platform/static/styles.css tests/test_api.py
git commit -m "feat: expose local market intelligence api"
```

---

### Task 10: Digestible Dashboard Views

**Files:**
- Modify: `src/mi_platform/templates/index.html`
- Modify: `src/mi_platform/templates/portfolio.html`
- Modify: `src/mi_platform/static/styles.css`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: server-rendered `brief`, `recommendations`, and `holdings`.
- Produces: dashboard pages that render latest brief, generate button, recommendation groups, and portfolio table.

- [ ] **Step 1: Add dashboard rendering assertions**

Append to `tests/test_api.py`:

```python

def test_dashboard_renders_digestible_home(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path, database_path=tmp_path / "app.db")
    app = create_app(settings)
    client = TestClient(app)
    client.post("/api/briefs/generate")

    response = client.get("/")

    assert response.status_code == 200
    assert "What should I do with my money this week?" in response.text
    assert "Generate Brief" in response.text
    assert "Deploy New Cash" in response.text


def test_portfolio_page_renders_seed_holdings() -> None:
    app = create_app()
    client = TestClient(app)

    response = client.get("/portfolio")

    assert response.status_code == 200
    assert "MRVL" in response.text
    assert "NVDA" in response.text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_api.py::test_dashboard_renders_digestible_home -v`

Expected: FAIL because the temporary dashboard does not include the required copy.

- [ ] **Step 3: Replace dashboard template**

Replace `src/mi_platform/templates/index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Market Intelligence</title>
    <link rel="stylesheet" href="/static/styles.css">
  </head>
  <body>
    <header class="topbar">
      <a class="brand" href="/">Market Intelligence</a>
      <nav>
        <a href="/portfolio">Portfolio</a>
      </nav>
    </header>
    <main class="shell">
      <section class="brief-head">
        <div>
          <p class="eyebrow">Latest Brief</p>
          <h1>What should I do with my money this week?</h1>
          {% if brief %}
            <p class="muted">{{ brief.summary }}</p>
          {% else %}
            <p class="muted">No brief has been generated yet.</p>
          {% endif %}
        </div>
        <form method="post" action="/api/briefs/generate">
          <button type="submit">Generate Brief</button>
        </form>
      </section>

      {% set groups = {
        "Deploy New Cash": ["buy", "add"],
        "Trim / Sell Candidates": ["trim", "sell", "avoid"],
        "Hold / Add Candidates": ["hold"],
        "Watchlist": ["watch"]
      } %}

      {% for title, actions in groups.items() %}
        <section class="band">
          <h2>{{ title }}</h2>
          <div class="grid">
            {% for item in recommendations if item.action.value in actions %}
              <article class="card">
                <div class="card-top">
                  <strong>{{ item.ticker }}</strong>
                  <span>{{ item.action.value|upper }}</span>
                </div>
                <p class="conviction">Conviction {{ item.conviction }}/100</p>
                <p class="money">${{ "%.2f"|format(item.suggested_dollar_move) }}</p>
                <p>{{ item.main_reason }}</p>
                <details>
                  <summary>Evidence and risk</summary>
                  <p>{{ item.main_risk }}</p>
                  <p>{{ item.staged_entry_plan }}</p>
                  <p>{{ item.catalyst_window }}</p>
                  <p>{{ item.source_item_ids|length }} cited sources</p>
                </details>
              </article>
            {% endfor %}
          </div>
        </section>
      {% endfor %}
    </main>
  </body>
</html>
```

- [ ] **Step 4: Replace portfolio template**

Replace `src/mi_platform/templates/portfolio.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Portfolio</title>
    <link rel="stylesheet" href="/static/styles.css">
  </head>
  <body>
    <header class="topbar">
      <a class="brand" href="/">Market Intelligence</a>
      <nav>
        <a href="/portfolio">Portfolio</a>
      </nav>
    </header>
    <main class="shell">
      <section class="brief-head">
        <div>
          <p class="eyebrow">Manual Seed</p>
          <h1>Portfolio</h1>
          <p class="muted">Approximate holdings from the brokerage screenshots.</p>
        </div>
      </section>
      <section class="band">
        <table>
          <thead>
            <tr>
              <th>Ticker</th>
              <th>Company</th>
              <th>Value</th>
              <th>Weight</th>
              <th>Tags</th>
            </tr>
          </thead>
          <tbody>
            {% for holding in holdings %}
              <tr>
                <td><strong>{{ holding.ticker }}</strong></td>
                <td>{{ holding.company_name }}</td>
                <td>${{ "%.2f"|format(holding.current_value or 0) }}</td>
                <td>{{ "%.2f"|format(holding.portfolio_weight or 0) }}%</td>
                <td>{{ ", ".join(holding.tags) }}</td>
              </tr>
            {% endfor %}
          </tbody>
        </table>
      </section>
    </main>
  </body>
</html>
```

- [ ] **Step 5: Replace CSS**

Replace `src/mi_platform/static/styles.css`:

```css
:root {
  color-scheme: light;
  --bg: #f6f7f9;
  --ink: #15191f;
  --muted: #657080;
  --line: #d8dde5;
  --panel: #ffffff;
  --accent: #0f6b5f;
  --accent-ink: #ffffff;
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

a {
  color: inherit;
  text-decoration: none;
}

.topbar {
  align-items: center;
  background: var(--panel);
  border-bottom: 1px solid var(--line);
  display: flex;
  justify-content: space-between;
  padding: 14px 24px;
}

.brand {
  font-weight: 700;
}

.shell {
  margin: 0 auto;
  max-width: 1180px;
  padding: 28px 20px 48px;
}

.brief-head {
  align-items: center;
  display: flex;
  gap: 24px;
  justify-content: space-between;
  margin-bottom: 26px;
}

.eyebrow {
  color: var(--accent);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0;
  margin: 0 0 6px;
  text-transform: uppercase;
}

h1 {
  font-size: clamp(30px, 5vw, 54px);
  letter-spacing: 0;
  line-height: 1.02;
  margin: 0;
}

h2 {
  font-size: 20px;
  margin: 0 0 14px;
}

.muted {
  color: var(--muted);
  max-width: 740px;
}

button {
  background: var(--accent);
  border: 0;
  border-radius: 6px;
  color: var(--accent-ink);
  cursor: pointer;
  font: inherit;
  font-weight: 700;
  padding: 12px 16px;
  white-space: nowrap;
}

.band {
  border-top: 1px solid var(--line);
  padding: 22px 0;
}

.grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
}

.card {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 14px;
}

.card-top {
  align-items: center;
  display: flex;
  justify-content: space-between;
}

.card-top span {
  color: var(--accent);
  font-size: 12px;
  font-weight: 800;
}

.conviction {
  color: var(--muted);
  margin-bottom: 0;
}

.money {
  font-size: 24px;
  font-weight: 800;
  margin: 8px 0;
}

details {
  border-top: 1px solid var(--line);
  margin-top: 12px;
  padding-top: 10px;
}

summary {
  cursor: pointer;
  font-weight: 700;
}

table {
  background: var(--panel);
  border-collapse: collapse;
  width: 100%;
}

th,
td {
  border-bottom: 1px solid var(--line);
  padding: 10px;
  text-align: left;
}

th {
  color: var(--muted);
  font-size: 13px;
}

@media (max-width: 720px) {
  .brief-head {
    align-items: flex-start;
    flex-direction: column;
  }

  table {
    font-size: 14px;
  }
}
```

- [ ] **Step 6: Run dashboard tests**

Run: `pytest tests/test_api.py -v`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/mi_platform/templates/index.html src/mi_platform/templates/portfolio.html src/mi_platform/static/styles.css tests/test_api.py
git commit -m "feat: render digestible local dashboard"
```

---

### Task 11: End-To-End Verification And Run Documentation

**Files:**
- Modify: `README.md`
- Test: full test suite and local server smoke test.

**Interfaces:**
- Consumes: all previous tasks.
- Produces: documented local run path and verified working app.

- [ ] **Step 1: Update README with operating instructions**

Replace `README.md`:

````markdown
# Market Intelligence

Backend-first local dashboard for weekly portfolio-aware investment intelligence briefs.

This is decision support. It does not execute trades and it is not a regulated financial advisor workflow.

## What V1 Does

- Seeds the user's current portfolio from brokerage screenshots.
- Tracks roughly `$3,006.53` cash plus `$20,000` incoming capital.
- Generates a manual weekly brief from the local dashboard.
- Stores holdings, source trails, committee reviews, recommendations, and briefs in SQLite.
- Produces conviction-ranked allocation recommendations with buy/add/hold/trim/sell/watch/avoid actions.
- Uses aggressive but bounded allocation guardrails.
- Runs offline deterministic committee analysis by default.
- Can use an OpenAI-backed committee when `MI_USE_OPENAI_COMMITTEE=true` and `MI_OPENAI_API_KEY` are set.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Run

```bash
market-intel
```

Open `http://127.0.0.1:8000`.

Click `Generate Brief` to create the latest weekly brief.

## Optional OpenAI Committee

Store the real key in `.env` or your shell environment. Never commit `.env`.

```bash
export MI_USE_OPENAI_COMMITTEE=true
export MI_OPENAI_API_KEY="your_api_key"
export MI_OPENAI_MODEL="gpt-5.5"
market-intel
```

If these variables are not set, the app uses deterministic offline committee analysis so the dashboard and tests still work.
````

- [ ] **Step 2: Run full tests**

Run: `pytest -v`

Expected: PASS for all tests.

- [ ] **Step 3: Run lint**

Run: `ruff check .`

Expected: PASS with `All checks passed!`.

- [ ] **Step 4: Run local server smoke test**

Run: `market-intel`

Expected: Uvicorn starts on `http://127.0.0.1:8000`.

In a second terminal, run:

```bash
curl -s http://127.0.0.1:8000/api/portfolio
```

Expected output contains:

```json
"holding_count":26
```

Then run:

```bash
curl -s -X POST http://127.0.0.1:8000/api/briefs/generate
```

Expected output contains:

```json
"status":"complete"
```

- [ ] **Step 5: Commit**

```bash
git add README.md
git commit -m "docs: document local dashboard workflow"
```

---

## Self-Review Checklist

- Spec coverage: Tasks cover portfolio seed, capital plan, durable artifacts, source items, candidate generation, scoring, committee review, recommendations, weekly brief persistence, local API, dashboard, and historical brief storage through `list_weekly_briefs()`.
- Scope control: V1 excludes brokerage login, trade execution, daily alerts, tax lots, paid feeds, and autonomous decisions.
- Type consistency: Domain models are defined before use; later tasks consume exact model and method names from earlier tasks.
- Evidence traceability: Recommendations carry `source_item_ids`, committee reviews carry `evidence_source_ids`, and stored source items preserve URLs.
- Guardrails: Scoring task enforces max single-name and speculative caps through `recommend_action()`.
- Minimal user work: Dashboard home opens to latest brief and has one primary generate action.
