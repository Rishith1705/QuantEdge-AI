"""How far equity has fallen from its highest point."""
from __future__ import annotations

import pandas as pd


def drawdown(equity: pd.Series, capital: float) -> pd.Series:
    return equity / equity.cummax().clip(lower=capital) - 1
