"""The five factors. Each `score(prices)` returns -100 (bearish) to +100 (bullish)."""
from __future__ import annotations

import pandas as pd

from factors import momentum, overnight_shock, trend, volatility, volume

FACTORS = {"trend": trend, "momentum": momentum, "volatility": volatility,
           "volume": volume, "osa": overnight_shock}


def score_all(prices: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({name: module.score(prices) for name, module in FACTORS.items()})
