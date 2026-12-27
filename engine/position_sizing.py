"""How many shares to buy."""
from __future__ import annotations

import math
from dataclasses import dataclass

from backtesting.execution import charges
from config import BUY, Settings


@dataclass(frozen=True)
class Size:
    quantity: int
    limited_by: str


def position_size(equity: float, cash: float, entry: float, stop: float, settings: Settings) -> Size:
    """floor(equity x risk% / (entry - stop)), then capped by exposure and by cash."""
    if not 0 < stop < entry:
        return Size(0, "the stop is not below the entry price")
    limits = {
        "risk per trade": math.floor(equity * settings.risk.per_trade / (entry - stop)),
        "maximum exposure": math.floor(equity * settings.risk.max_exposure / entry),
        "available cash": math.floor((cash - charges(BUY, cash, settings.costs)) / entry),
    }
    limited_by = min(limits, key=limits.get)
    return Size(max(0, limits[limited_by]), limited_by)
