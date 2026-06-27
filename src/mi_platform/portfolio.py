from datetime import datetime, timezone
import json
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
