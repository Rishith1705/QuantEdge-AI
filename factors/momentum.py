"""Momentum: how fast price is moving, and whether that is speeding up."""
from __future__ import annotations

import numpy as np
import pandas as pd

from factors.common import daily_volatility, rsi


def score(prices: pd.DataFrame) -> pd.Series:
    """100 x (0.4 RSI + 0.4 rate of change + 0.2 direction).

    RSI is capped at 30 and 70, so an extreme reading adds nothing and cannot
    trigger a trade by itself.
    """
    strength = rsi(prices.close)
    level = ((strength - 50) / 20).clip(-1, 1)
    normal_move = daily_volatility(prices.close) * np.sqrt(10)
    speed = np.tanh(prices.close.pct_change(10, fill_method=None) / normal_move)
    direction = np.sign(strength.diff(3))
    return 100 * (0.4 * level + 0.4 * speed + 0.2 * direction)
