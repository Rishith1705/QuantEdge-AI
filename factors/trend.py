"""Trend strength: are short, medium and long averages lined up?"""
from __future__ import annotations

import numpy as np
import pandas as pd

from factors.common import atr, ema


def score(prices: pd.DataFrame) -> pd.Series:
    """100 x (0.5 alignment + 0.3 price position + 0.2 separation)."""
    fast, mid, slow = (ema(prices.close, n) for n in (20, 50, 200))
    alignment = ((fast > mid) & (mid > slow)).astype(float) - ((fast < mid) & (mid < slow)).astype(float)
    position = sum(np.sign(prices.close - line) for line in (fast, mid, slow)) / 3
    separation = np.tanh((fast - mid) / (2 * atr(prices)))
    return (100 * (0.5 * alignment + 0.3 * position + 0.2 * separation)).where(slow.notna())
