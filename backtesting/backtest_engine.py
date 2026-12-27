"""Day-by-day simulation: decide at one close, trade at the next open."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from backtesting.execution import Bar, charges, exit_fill
from config import BUY, OUT, SELL, Settings
from engine.decision_engine import Decision
from engine.signal_explainer import explain
from engine.strategy import Signals, make_plan
from risk.risk_manager import RiskManager

Window = tuple[pd.Timestamp, pd.Timestamp]


@dataclass
class Trade:
    entry_day: pd.Timestamp
    entry: float
    quantity: int
    stop: float
    target: float
    planned_loss: float
    equity_before: float
    decision: Decision
    fees: float
    top: float                          # highest close so far, for the trailing stop
    exit_day: pd.Timestamp | None = None
    exit: float = 0.0
    exit_reason: str = ""

    @property
    def pnl(self) -> float:
        """Profit after charges. Slippage is already inside both prices."""
        return self.quantity * (self.exit - self.entry) - self.fees

    @property
    def days_held(self) -> int:
        return (self.exit_day - self.entry_day).days


@dataclass
class Result:
    equity: pd.Series
    exposure: pd.Series
    trades: list[Trade]
    costs: float                        # charges plus slippage, in rupees
    journal: pd.DataFrame | None = None
    risk: RiskManager | None = None
    cash: float = 0.0
    open_trade: Trade | None = None


def to_bars(prices: pd.DataFrame) -> list[Bar]:
    return [Bar(*row) for row in prices[["open", "high", "low", "close"]].to_numpy().tolist()]


def run(signals: Signals, settings: Settings, window: Window) -> Result:
    """Simulate `window`. A position still open at the end stays open, valued at the close."""
    days, bars, ranges = signals.prices.index, to_bars(signals.prices), signals.atr.tolist()
    first, last = days.searchsorted(window[0]), days.searchsorted(window[1], side="right")
    first = max(first, 1)               # the first day needs a previous close
    if first >= last:
        raise ValueError("There are no trading days in this date range.")
    slip = settings.costs.slippage
    cash = settings.risk.capital
    desk = RiskManager(settings.risk, cash)
    trade: Trade | None = None
    trades, equity, exposure, journal = [], [], [], []
    paid = 0.0

    def sell(day: pd.Timestamp, price: float, reason: str) -> None:
        nonlocal cash, trade, paid
        fill = price * (1 - slip)
        fee = charges(SELL, trade.quantity * fill, settings.costs)
        cash += trade.quantity * fill - fee
        paid += fee + trade.quantity * (price - fill)
        trade.fees += fee
        trade.exit_day, trade.exit, trade.exit_reason = day, fill, reason
        trades.append(trade)
        trade = None

    for i in range(first, last):
        day, bar, call = days[i], bars[i], signals.decisions[i - 1]
        desk.start_day(day)
        did, note = ("Hold", "") if trade else ("No trade", "")

        # At the open: close a position that a risk limit or a SELL signal ended.
        if trade:
            reason = desk.must_exit or ("SELL signal" if call.action == SELL else None)
            if reason:
                sell(day, bar.open, reason)
                did, note = "Exit", reason

        # At the open: buy, unless a limit forbids it.
        elif call.action == BUY:
            entry = bar.open * (1 + slip)
            plan = make_plan(entry, ranges[i - 1], desk.equity, cash, settings)
            if desk.entry_block:
                did, note = "Blocked", desk.entry_block
            elif plan.quantity == 0:
                did, note = "Blocked", f"no whole share fits: {plan.limited_by}"
            else:
                fee = charges(BUY, plan.quantity * entry, settings.costs)
                cash -= plan.quantity * entry + fee
                paid += fee + plan.quantity * (entry - bar.open)
                trade = Trade(day, entry, plan.quantity, plan.stop, plan.target, plan.max_loss,
                              desk.equity, call, fee, bar.close)
                did, note = "Enter", f"sized by {plan.limited_by}"

        # During the day: the stop or the target.
        if trade and (fill := exit_fill(bar, trade.stop, trade.target)):
            sell(day, *fill)
            did, note = ("Enter and exit" if did == "Enter" else "Exit"), fill[1]

        # At the close: value the account, check the limits, trail the stop.
        held = trade.quantity * bar.close if trade else 0.0
        desk.end_day(day, cash + held)
        if trade and settings.strategy.trail_atr:
            trade.top = max(trade.top, bar.close)
            trade.stop = max(trade.stop, trade.top - settings.strategy.trail_atr * ranges[i])
        equity.append(cash + held)
        exposure.append(held / (cash + held))
        journal.append((call.action, call.score, call.confidence, did, note, i - 1))

    index = days[first:last]
    table = pd.DataFrame(journal, index, ["signal", "score", "confidence", "did", "note", "row"])
    return Result(pd.Series(equity, index), pd.Series(exposure, index), trades, paid, table, desk, cash, trade)


def rejected(signals: Signals, result: Result) -> pd.DataFrame:
    """Days when the score was high enough to buy, or a BUY was given, but nothing was bought."""
    rows = []
    for day, entry in result.journal.iterrows():
        call = signals.decisions[entry.row]
        if entry.did == "Blocked":
            rows.append((day, call.score, f"Risk control: {entry.note}"))
        elif entry.did == "Hold" and call.action == BUY:
            rows.append((day, call.score, "Already holding a position"))
        elif call.action == OUT and call.factors and not call.objections[0].startswith("the score"):
            rows.append((day, call.score, "; ".join(call.objections).capitalize()))
    return pd.DataFrame(rows, columns=["Date", "Score", "Why it was refused"]).set_index("Date")


def trade_table(result: Result) -> pd.DataFrame:
    return pd.DataFrame([{
        "Bought": t.entry_day, "Sold": t.exit_day, "Shares": t.quantity, "Entry": t.entry, "Exit": t.exit,
        "Stop": t.stop, "Target": t.target, "Profit (Rs)": t.pnl, "Profit (% of equity)": 100 * t.pnl / t.equity_before,
        "Days": t.days_held, "Exit reason": t.exit_reason, "Why it bought": explain(t.decision),
    } for t in result.trades])
