"""Simple strategies that ours has to beat. They pay the same costs."""
from __future__ import annotations

import math

import pandas as pd

from backtesting.backtest_engine import Result, Trade, Window, to_bars
from backtesting.execution import charges
from config import BUY, SELL, Settings
from engine.decision_engine import Decision
from factors.common import ema


def follow(prices: pd.DataFrame, wanted: list[bool], settings: Settings, window: Window,
           share: float = 1.0) -> Result:
    """Hold `share` of equity while yesterday's `wanted` was true, otherwise cash."""
    days, bars = prices.index, to_bars(prices)
    first = max(days.searchsorted(window[0]), 1)
    last = days.searchsorted(window[1], side="right")
    cash, paid, slip = settings.risk.capital, 0.0, settings.costs.slippage
    trade: Trade | None = None
    trades, equity, exposure = [], [], []
    for i in range(first, last):
        bar = bars[i]
        if wanted[i - 1] and trade is None:
            price = bar.open * (1 + slip)
            budget = cash * share
            quantity = math.floor((budget - charges(BUY, budget, settings.costs)) / price)
            fee = charges(BUY, quantity * price, settings.costs)
            trade = Trade(days[i], price, quantity, 0.0, math.inf, 0.0, cash, Decision(BUY, 0, 0), fee, 0.0)
            cash -= quantity * price + fee
            paid += fee + quantity * (price - bar.open)
        elif trade and not wanted[i - 1]:
            price = bar.open * (1 - slip)
            fee = charges(SELL, trade.quantity * price, settings.costs)
            cash += trade.quantity * price - fee
            paid += fee + trade.quantity * (bar.open - price)
            trade.fees += fee
            trade.exit_day, trade.exit, trade.exit_reason = days[i], price, "rule"
            trades.append(trade)
            trade = None
        held = trade.quantity * bar.close if trade else 0.0
        equity.append(cash + held)
        exposure.append(held / (cash + held))
    index = days[first:last]
    return Result(pd.Series(equity, index), pd.Series(exposure, index), trades, paid, cash=cash, open_trade=trade)


def buy_and_hold(prices: pd.DataFrame, settings: Settings, window: Window, share: float = 1.0) -> Result:
    return follow(prices, [True] * len(prices), settings, window, share)


def ema_crossover(prices: pd.DataFrame, settings: Settings, window: Window) -> Result:
    """Fully invested while the 20-day average is above the 50-day average."""
    return follow(prices, (ema(prices.close, 20) > ema(prices.close, 50)).tolist(), settings, window)
