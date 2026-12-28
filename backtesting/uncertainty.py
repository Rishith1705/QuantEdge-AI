"""How much of a result could be luck? Reads finished trades only, so it cannot change any rule."""
from __future__ import annotations

import math

import numpy as np

from backtesting.backtest_engine import Result

MIN_TRADES = 5


def average_trade_range(result: Result, draws: int = 10_000, seed: int = 7) -> dict[str, float]:
    """A 95% range for the average trade, as a share of equity, from a bootstrap.

    Each draw picks as many trades as we made, at random and with repeats, and takes their average.
    If the range includes zero, these trades cannot separate skill from luck.
    """
    returns = np.array([t.pnl / t.equity_before for t in result.trades])
    average = float(returns.mean()) if len(returns) else math.nan
    if len(returns) < MIN_TRADES:
        return {"trades": len(returns), "average": average, "low": math.nan, "high": math.nan}
    picks = np.random.default_rng(seed).choice(returns, size=(draws, len(returns)))
    low, high = np.percentile(picks.mean(axis=1), [2.5, 97.5])
    return {"trades": len(returns), "average": average, "low": float(low), "high": float(high)}


def verdict(luck: dict[str, float]) -> str:
    if math.isnan(luck["low"]):
        return "Too few trades to measure"
    if luck["low"] > 0:
        return "Probably better than zero"
    return "Probably worse than zero" if luck["high"] < 0 else "Could be luck"
