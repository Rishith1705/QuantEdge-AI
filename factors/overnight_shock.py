"""Overnight Shock Absorption (OSA): our own factor.

News lands while the market is shut, so the open is a surprise and the day is the
response. OSA asks whether buyers repaired bad surprises and defended good ones.
"""
from __future__ import annotations

import pandas as pd

from factors.common import atr

HALF_LIFE = 3       # days for an event to lose half its importance
WINDOW = 10
FULL_SHOCK = 0.5    # a gap of half an ATR counts as a full shock


def details(prices: pd.DataFrame) -> pd.DataFrame:
    """Every step of the calculation, for the dashboard and the tests."""
    before = prices.close.shift()
    gap = prices.open - before
    day = prices.close - prices.open
    span = (prices.high - prices.low).where(lambda s: s > 0)
    shock = (gap.abs() / (FULL_SHOCK * atr(prices).shift())).clip(upper=1)
    # +1: a fall was fully repaired or a rise fully extended. -1: the opposite.
    response = (day / gap.abs().where(gap != 0)).clip(-1, 1).fillna(0)
    # A rise that keeps rising is ordinary momentum, so it earns half credit.
    response = response.where(~((gap > 0) & (response > 0)), response / 2)
    close_place = (2 * (prices.close - prices.low) / span - 1).fillna(0)
    return pd.DataFrame({"gap": gap / before, "recovery": day / prices.open, "shock": shock,
                         "response": response, "close_place": close_place,
                         "event": 0.6 * response + 0.4 * close_place})


def score(prices: pd.DataFrame) -> pd.Series:
    """Shock-weighted average of recent events. Few shocks means a score near zero."""
    parts = details(prices)
    decay = [0.5 ** (k / HALF_LIFE) for k in range(WINDOW)]
    total = sum(w * (parts.shock * parts.event).shift(k) for k, w in enumerate(decay))
    weight = sum(w * parts.shock.shift(k) for k, w in enumerate(decay))
    return 100 * total / weight.clip(lower=1.0).where(weight.notna())
