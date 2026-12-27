"""Numbers for the report."""
import numpy as np
import pandas as pd

from .backtest import Result
from .config import Config


def drawdown(equity: pd.Series, capital: float) -> pd.Series:
    return equity / equity.cummax().clip(lower=capital) - 1


def by_period(equity: pd.Series, capital: float, rule: str) -> pd.Series:
    """Profit per calendar period ("ME" month, "YE" year)."""
    ends = equity.resample(rule).last()
    return ends / ends.shift(fill_value=capital) - 1


def sharpe(equity: pd.Series, capital: float) -> float:
    returns = equity.pct_change(fill_method=None)
    returns.iloc[0] = equity.iloc[0] / capital - 1
    spread = returns.std()
    return float(returns.mean() / spread * np.sqrt(252)) if spread > 0 else 0.0


def summary(result: Result, cfg: Config) -> dict[str, float]:
    equity, trades = result.equity, result.trades
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    gains = [t.pnl for t in trades if t.pnl > 0]
    losses = [-t.pnl for t in trades if t.pnl <= 0]
    months = by_period(equity, cfg.capital, "ME")
    total = equity.iloc[-1] / cfg.capital - 1
    return {
        "total": total,
        "yearly": (1 + total) ** (1 / years) - 1,
        "sharpe": sharpe(equity, cfg.capital),
        "max_drawdown": float(drawdown(equity, cfg.capital).min()),
        "trades": len(trades),
        "longs": sum(t.side > 0 for t in trades),
        "win_rate": len(gains) / len(trades) if trades else 0.0,
        "profit_factor": sum(gains) / sum(losses) if losses else float("inf"),
        "worst_trade": min((t.pnl / t.equity_before for t in trades), default=0.0),
        "months": len(months),
        "months_on_target": int((months >= cfg.month_target).sum()),
        "worst_month": float(months.min()),
        "invested": float((result.exposure != 0).mean()),
        "avg_exposure": float(result.exposure.mean()),
        "costs": result.costs / cfg.capital,
    }


def hold(prices: pd.DataFrame, cfg: Config, start: str, end: str, share: float = 1.0) -> pd.Series:
    """Benchmark: keep `share` of capital in NIFTY (price only), with the same carry charge."""
    close = prices.close
    nights = close.index.to_series().diff().dt.days
    daily = share * (close.pct_change(fill_method=None) - cfg.carry * nights / 365)
    return cfg.capital * (1 + daily.loc[start:end]).cumprod()
