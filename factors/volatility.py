"""Volatility regime: is this a normal market to hold shares in?"""
from __future__ import annotations

import numpy as np
import pandas as pd

from factors.common import atr, daily_volatility


def rank(prices: pd.DataFrame) -> pd.Series:
    """Today's volatility against the past year: 0 = calmest, 1 = wildest."""
    measures = (atr(prices) / prices.close, daily_volatility(prices.close))
    return sum(m.rolling(252, min_periods=120).rank(pct=True) for m in measures) / 2


def score(prices: pd.DataFrame) -> pd.Series:
    """Moderate is good (+50), very calm is neutral (0), wild is bad (down to -100)."""
    where = rank(prices)
    return pd.Series(np.interp(where, [0, 0.2, 0.6, 0.8, 1.0], [0, 50, 50, 0, -100]),
                     prices.index).where(where.notna())
