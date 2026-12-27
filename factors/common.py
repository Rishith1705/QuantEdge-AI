"""Indicators shared by several factors. Row t uses rows up to t only."""
from __future__ import annotations

import numpy as np
import pandas as pd


def ema(series: pd.Series, days: int) -> pd.Series:
    return series.ewm(span=days, adjust=False, min_periods=days).mean()


def atr(prices: pd.DataFrame, days: int = 14) -> pd.Series:
    """Average true range with Wilder smoothing: a normal day's travel, in rupees."""
    before = prices.close.shift()
    spans = pd.concat([prices.high - prices.low, (prices.high - before).abs(),
                       (prices.low - before).abs()], axis=1)
    return spans.max(axis=1, skipna=False).ewm(alpha=1 / days, adjust=False, min_periods=days).mean()


def rsi(close: pd.Series, days: int = 14) -> pd.Series:
    change = close.diff()
    rise = change.clip(lower=0).ewm(alpha=1 / days, adjust=False, min_periods=days).mean()
    fall = (-change.clip(upper=0)).ewm(alpha=1 / days, adjust=False, min_periods=days).mean()
    return (100 * rise / (rise + fall)).where(rise + fall > 0, 50.0).where(rise.notna())


def daily_volatility(close: pd.Series, days: int = 20) -> pd.Series:
    return np.log(close).diff().rolling(days).std()
