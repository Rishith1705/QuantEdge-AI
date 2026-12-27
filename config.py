"""All settings in one place. Percentages are fractions: 0.005 means 0.5%."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORE = ROOT / "data" / "store"
ARTIFACTS = ROOT / "artifacts"

APP_NAME = "QuantEdge AI"
TAGLINE = "Five factors. One decision. Explainable trading intelligence."
SYMBOL, SYMBOL_NAME = "NIFTYBEES.NS", "Nippon India ETF Nifty 50 BeES"
INDEX_SYMBOL = "^NSEI"          # used only to check the ETF's prices
FIRST_DAY = "2015-01-01"

BUY, SELL, OUT = "BUY", "SELL", "STAY OUT"
FACTOR_NAMES = {"trend": "Trend strength", "momentum": "Momentum", "volatility": "Volatility regime",
                "volume": "Volume confirmation", "osa": "Overnight shock absorption"}

FACTOR_REASONS = {
    "trend": "Markets that have been rising often keep rising for a while, so we prefer to buy with the trend.",
    "momentum": "A trend can be old and tired. Momentum checks that the move still has speed.",
    "volatility": "In wild markets, stops are hit more often and gaps are larger, so we hold back.",
    "volume": "A move that many people traded is more believable than one on a quiet day.",
    "osa": "News lands while the market is shut. How buyers respond to a surprise open shows real demand.",
}


def _weights() -> dict[str, float]:
    return {"trend": 0.25, "momentum": 0.20, "volatility": 0.15, "volume": 0.20, "osa": 0.20}


@dataclass(frozen=True)
class Strategy:
    weights: dict[str, float] = field(default_factory=_weights)
    buy_at: float = 35.0
    sell_at: float = -35.0
    max_vol_rank: float = 0.95      # above this past-year rank, volatility is excessive
    stop_atr: float = 2.0
    target_atr: float = 3.0
    trail_atr: float | None = None  # e.g. 2.5 turns the trailing stop on


@dataclass(frozen=True)
class Risk:
    capital: float = 1_000_000.0
    per_trade: float = 0.005
    max_exposure: float = 1.0
    daily_loss: float = 0.01
    weekly_loss: float = 0.03
    max_drawdown: float = 0.10
    month_target: float = 0.02      # a yardstick, never a promise


@dataclass(frozen=True)
class Costs:
    """Assumed NSE delivery charges. Check a current broker schedule before relying on them."""
    brokerage: float = 0.0003       # of trade value, each side
    brokerage_cap: float = 20.0     # rupees per order
    exchange: float = 0.0000307     # exchange and regulator charges, each side
    stamp_buy: float = 0.00015
    stt_sell: float = 0.00001
    gst: float = 0.18               # on brokerage and exchange charges
    depository_sell: float = 15.34  # rupees per sell order
    slippage: float = 0.0005        # each side, applied to the price


@dataclass(frozen=True)
class Settings:
    strategy: Strategy = field(default_factory=Strategy)
    risk: Risk = field(default_factory=Risk)
    costs: Costs = field(default_factory=Costs)

    def __post_init__(self) -> None:
        w = self.strategy.weights
        if set(w) != set(FACTOR_NAMES) or min(w.values()) < 0 or sum(w.values()) <= 0:
            raise ValueError("Weights need all five factors, none negative, and at least one above zero.")
        if not self.strategy.sell_at < self.strategy.buy_at:
            raise ValueError("The sell threshold must be below the buy threshold.")
        if min(self.strategy.stop_atr, self.strategy.target_atr, self.risk.capital, self.risk.per_trade) <= 0:
            raise ValueError("Capital, risk per trade, stop and target must be above zero.")
