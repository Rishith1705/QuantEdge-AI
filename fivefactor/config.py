"""Every number the system uses. Change behaviour here, not in the logic."""
from dataclasses import dataclass, field

DESIGN = ("2016-01-01", "2023-12-31")   # may be looked at freely
SEALED = ("2024-01-01", "2026-12-31")   # opened only by `python -m fivefactor final`


def default_weights() -> dict[str, float]:
    # Equal on purpose: eight years is too little evidence to rank the factors.
    return {"trend": 0.20, "fear": 0.20, "rupee": 0.20, "dip": 0.20, "curiosity": 0.20}


@dataclass(frozen=True)
class Config:
    # Decision
    weights: dict[str, float] = field(default_factory=default_weights)
    buy_at: float = 0.20          # conviction needed to buy
    sell_at: float = -0.35        # stricter: shares drift up, so shorts need more proof
    min_agree: float = 0.6        # share of factors on the same side (3 of 5)
    lean: float = 0.10            # a score smaller than this counts as "no opinion"

    # Exits, in multiples of ATR (the average daily range)
    stop_atr: float = 2.0
    trail_atr: float = 3.0
    banked_atr: float = 1.0       # tighter trail once the monthly target is reached

    # Money
    capital: float = 10_000_000   # Rs 1 crore, simulated
    lot: int = 65                 # units per futures lot, held constant
    risk_per_trade: float = 0.01  # planned loss if the stop is hit
    max_leverage: float = 1.5
    month_target: float = 0.01
    month_loss: float = 0.03
    max_drawdown: float = 0.12    # stop trading for good

    # Costs
    cost_side: float = 0.0005     # 0.05% each way: tax, brokerage, fees, slippage
    carry: float = 0.05           # yearly cost of holding a long future; shorts get no credit
