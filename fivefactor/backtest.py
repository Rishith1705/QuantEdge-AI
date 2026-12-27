"""Day-by-day simulation. Decide at today's close, trade at tomorrow's open."""
from dataclasses import dataclass, replace
from typing import NamedTuple

import pandas as pd

from .config import Config
from .engine import BUY, OUT, Decision, decide
from .factors import atr
from .risk import RiskDesk, lots_for


class Bar(NamedTuple):
    day: pd.Timestamp
    open: float
    high: float
    low: float
    close: float


@dataclass
class Trade:
    side: int                    # +1 long, -1 short
    lots: int
    entry_day: pd.Timestamp
    entry: float
    stop: float
    best: float                  # most favourable close so far
    equity_before: float
    reason: str
    exit_day: pd.Timestamp | None = None
    exit: float = 0.0
    exit_reason: str = ""
    pnl: float = 0.0             # after costs


@dataclass
class Result:
    equity: pd.Series
    trades: list[Trade]
    journal: pd.DataFrame        # one row per day, including the days we stayed out
    exposure: pd.Series          # signed position value / equity at the close
    costs: float


def decide_all(scores: pd.DataFrame, cfg: Config) -> list[Decision]:
    """One decision per row, each using that row only."""
    return [decide(dict(zip(scores.columns, row)), cfg) for row in scores.to_numpy().tolist()]


def run(prices: pd.DataFrame, scores: pd.DataFrame, cfg: Config, start: str, end: str) -> Result:
    return simulate(prices, decide_all(scores, cfg), cfg, start, end)


def simulate(prices: pd.DataFrame, calls: list[Decision], cfg: Config, start: str, end: str) -> Result:
    """Trade a list of decisions, one per row of `prices`."""
    ranges = atr(prices)
    inside = (prices.index >= start) & (prices.index <= end)
    first = max(int(inside.argmax()), 1)
    count = int(inside.sum())
    # Plain Python numbers: several times faster than NumPy ones in a day-by-day loop.
    rows = [Bar(day, *row) for day, row in
            zip(prices.index, prices[["open", "high", "low", "close"]].to_numpy().tolist())]
    ranges = ranges.tolist()

    equity = cfg.capital
    costs = 0.0
    desk = RiskDesk(cfg, peak=equity, month_start=equity)
    trade: Trade | None = None
    trades, journal, curve, exposure = [], [], [], []

    def book(amount: float, cost: float = 0.0) -> None:
        nonlocal equity, costs
        equity += amount - cost
        costs += cost
        if trade:
            trade.pnl += amount - cost

    def close(day, price: float, last: float, why: str) -> None:
        nonlocal trade
        units = trade.lots * cfg.lot
        book(trade.side * units * (price - last), units * price * cfg.cost_side)
        trade.exit_day, trade.exit, trade.exit_reason = day, price, why
        trades.append(trade)
        trade = None

    for i in range(first, first + count):
        yesterday, today = rows[i - 1], rows[i]
        call = calls[i - 1]
        day_range = ranges[i - 1]
        desk.new_day(today.day, equity)
        last = yesterday.close
        did = "hold" if trade else "stay out"

        # 1. At the open: exits the desk or the engine asked for last night.
        if trade:
            faded = call.conviction * trade.side <= 0
            why = desk.must_exit or ("factors no longer support it" if faded else None)
            if why:
                close(today.day, today.open, last, why)
                did = f"exit: {why}"

        # 2. At the open: a new trade, if the engine wants one and the desk allows it.
        if trade is None and did == "stay out" and call.action != OUT:
            side = 1 if call.action == BUY else -1
            distance = cfg.stop_atr * day_range
            lots = 0 if desk.entry_block else lots_for(equity, today.open, distance, cfg)
            if lots:
                trade = Trade(side, lots, today.day, today.open, today.open - side * distance,
                              today.open, equity, call.reason)
                book(0.0, lots * cfg.lot * today.open * cfg.cost_side)
                last = today.open
                did = "enter long" if side > 0 else "enter short"
            else:
                did = f"blocked: {desk.entry_block or 'one lot is too much risk'}"

        # 3. During the day: the stop. A gap through it fills at the open, not at the stop.
        if trade:
            hit = today.low <= trade.stop if trade.side > 0 else today.high >= trade.stop
            if hit:
                worst = min if trade.side > 0 else max
                close(today.day, worst(today.open, trade.stop), last, "stop")
                did = f"{did}, then stopped" if did.startswith("enter") else "exit: stop"

        # 4. At the close: mark to market, charge carry, trail the stop.
        if trade:
            units = trade.lots * cfg.lot
            nights = (today.day - yesterday.day).days
            carry = units * today.close * cfg.carry * nights / 365 if trade.side > 0 else 0.0
            book(trade.side * units * (today.close - last), carry)
        desk.close_of_day(equity)
        if trade:
            trade.best = (max if trade.side > 0 else min)(trade.best, today.close)
            width = cfg.banked_atr if desk.target_hit else cfg.trail_atr
            trailed = trade.best - trade.side * width * ranges[i]
            trade.stop = (max if trade.side > 0 else min)(trade.stop, trailed)

        curve.append(equity)
        exposure.append(trade.side * trade.lots * cfg.lot * today.close / equity if trade else 0.0)
        journal.append((today.day, call.action, call.conviction, did, call))

    # Close whatever is still open so the final trade is counted.
    if trade:
        close(today.day, today.close, today.close, "end of test")
        curve[-1] = equity

    days = prices.index[first:first + count]
    table = pd.DataFrame(journal, columns=["date", "signal", "conviction", "did", "call"])
    return Result(pd.Series(curve, days), trades, table.set_index("date"),
                  pd.Series(exposure, days), costs)


def without(cfg: Config, factor: str) -> Config:
    """The same system with one factor removed and the other weights scaled up."""
    return replace(cfg, weights={n: 0.0 if n == factor else w for n, w in cfg.weights.items()})
