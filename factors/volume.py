"""Volume confirmation: did the bigger-volume days go up or down?"""
from __future__ import annotations

import pandas as pd


def relative_volume(prices: pd.DataFrame) -> pd.Series:
    return prices.volume / prices.volume.rolling(20).mean()


def score(prices: pd.DataFrame, days: int = 10) -> pd.Series:
    """Volume-weighted balance of rises and falls, shrunk when volume is weak."""
    busy = relative_volume(prices)
    push = prices.close.pct_change(fill_method=None) * busy
    balance = push.rolling(days).sum() / push.abs().rolling(days).sum()
    return 100 * balance * busy.rolling(days).mean().clip(upper=1)
