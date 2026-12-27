"""Performance numbers, all calculated from simulated equity and trades."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from backtesting.backtest_engine import Result
from config import FACTOR_NAMES
from risk.drawdown import drawdown

YEAR = 252


def daily_returns(equity: pd.Series, capital: float) -> pd.Series:
    return equity / equity.shift(fill_value=capital) - 1


def monthly_returns(equity: pd.Series, capital: float) -> pd.Series:
    ends = equity.resample("ME").last()
    return ends / ends.shift(fill_value=capital) - 1


def summary(result: Result, capital: float, month_target: float = 0.02) -> dict[str, float]:
    """Ratios use a zero risk-free rate, and idle cash earns nothing. NaN means undefined."""
    equity, returns = result.equity, daily_returns(result.equity, capital)
    pnl = [t.pnl for t in result.trades]
    wins, losses = [p for p in pnl if p > 0], [p for p in pnl if p <= 0]
    years = max((equity.index[-1] - equity.index[0]).days, 1) / 365.25
    total = equity.iloc[-1] / capital - 1
    spread, downside = returns.std(), math.sqrt((returns.clip(upper=0) ** 2).mean())
    months = monthly_returns(equity, capital)
    return {
        "total_return": total,
        "cagr": (1 + total) ** (1 / years) - 1,
        "sharpe": returns.mean() / spread * math.sqrt(YEAR) if spread > 0 else math.nan,
        "sortino": returns.mean() / downside * math.sqrt(YEAR) if downside > 0 else math.nan,
        "max_drawdown": drawdown(equity, capital).min(),
        "trades": len(pnl),
        "win_rate": len(wins) / len(pnl) if pnl else math.nan,
        "profit_factor": sum(wins) / -sum(losses) if sum(losses) < 0 else math.nan,
        "average_win": float(np.mean(wins)) if wins else math.nan,
        "average_loss": float(np.mean(losses)) if losses else math.nan,
        "exposure": result.exposure.mean(),
        "time_invested": (result.exposure > 0).mean(),
        "costs": result.costs,
        "worst_day": returns.min(),
        "worst_trade": min((t.pnl / t.equity_before for t in result.trades), default=math.nan),
        "months": len(months),
        "months_on_target": int((months >= month_target).sum()),
        "worst_month": months.min(),
    }


def contribution_by_outcome(result: Result) -> pd.DataFrame:
    """Average push from each factor at entry, for winning and losing trades."""
    rows = {"Winning trades": [t for t in result.trades if t.pnl > 0],
            "Losing trades": [t for t in result.trades if t.pnl <= 0]}
    return pd.DataFrame({label: pd.DataFrame([t.decision.contributions for t in trades]).mean()
                         for label, trades in rows.items() if trades}).rename(index=FACTOR_NAMES)
