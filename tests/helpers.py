"""Small made-up markets, so every expected number can be worked out by hand."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from config import BUY, Costs, Settings
from engine.decision_engine import Decision
from engine.strategy import Signals

FREE = Costs(brokerage=0, exchange=0, stamp_buy=0, stt_sell=0, gst=0, depository_sell=0, slippage=0)
FREE_SETTINGS = replace(Settings(), costs=FREE)


def random_market(days: int = 700, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, days)))
    opens = np.r_[100, close[:-1]] * (1 + rng.normal(0, 0.004, days))
    spread = np.abs(rng.normal(0, 0.004, (2, days)))
    return pd.DataFrame({"open": opens, "high": np.maximum(opens, close) * (1 + spread[0]),
                         "low": np.minimum(opens, close) * (1 - spread[1]), "close": close,
                         "volume": rng.integers(1_000, 9_000, days).astype(float)},
                        index=pd.bdate_range("2018-01-01", periods=days, name="date"))


def scripted(bars: list[tuple[float, float, float, float]], actions: list[str], day_range: float = 1.0) -> Signals:
    """Fixed candles and fixed decisions, to test trading apart from the factors."""
    prices = pd.DataFrame(bars, columns=["open", "high", "low", "close"],
                          index=pd.bdate_range("2024-01-01", periods=len(bars))).astype(float)
    prices["volume"] = 1000.0
    flat = pd.Series(day_range, prices.index)
    calls = [Decision(a, 50.0 if a == BUY else 0.0, 50.0) for a in actions]
    return Signals(prices, pd.DataFrame(index=prices.index), flat * 0.5, flat, calls)


def window(signals: Signals):
    return signals.prices.index[0], signals.prices.index[-1]
