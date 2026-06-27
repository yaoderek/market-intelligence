### Task 3: Portfolio Seed And Snapshot Loader

**Files:**
- Create: `data/portfolio_seed.json`
- Create: `src/mi_platform/portfolio.py`
- Test: `tests/test_portfolio.py`

**Interfaces:**
- Consumes: `Holding`, `CapitalPlan`.
- Produces: `load_seed_holdings(path: Path) -> list[Holding]`, `default_capital_plan() -> CapitalPlan`, `portfolio_snapshot(holdings: list[Holding]) -> PortfolioSnapshot`.

**Seed Baseline (screenshot source of truth):**
- Visible holdings total current value: `$13,073.27`.
- Money market cash: `$3,006.53`.
- Total screenshot account value: `$16,079.80`.
- Incoming capital expectation: about `$20,000`.
- Holdings weights in seed rows currently sum to `81.76%`; cash is approximately `18.70%` of the visible account.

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
