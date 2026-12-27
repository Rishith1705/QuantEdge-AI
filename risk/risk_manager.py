"""Loss limits. Checked at every close; they act from the next open.

With daily candles a loss limit cannot act in the middle of a day, so a bad day
can end beyond its limit. The report shows how far.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from config import Risk


@dataclass
class RiskManager:
    limits: Risk
    equity: float
    peak: float = 0.0
    week_start: float = 0.0
    week: tuple[int, int] | None = None
    day_change: float = 0.0
    daily_hit: bool = False
    weekly_hit: bool = False
    shut: bool = False
    breaches: list[tuple[pd.Timestamp, str, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.peak = self.week_start = self.equity

    def start_day(self, day: pd.Timestamp) -> None:
        week = day.isocalendar()[:2]
        if week != self.week:
            self.week, self.week_start, self.weekly_hit = week, self.equity, False

    def end_day(self, day: pd.Timestamp, equity: float) -> None:
        self.day_change = equity / self.equity - 1
        self.equity, self.peak = equity, max(self.peak, equity)
        self.daily_hit = self.day_change <= -self.limits.daily_loss
        if self.daily_hit:
            self.breaches.append((day, "Daily loss", self.day_change))
        if not self.weekly_hit and self.week_change <= -self.limits.weekly_loss:
            self.weekly_hit = True
            self.breaches.append((day, "Weekly loss", self.week_change))
        if not self.shut and self.fall <= -self.limits.max_drawdown:
            self.shut = True
            self.breaches.append((day, "Overall drawdown", self.fall))

    @property
    def week_change(self) -> float:
        return self.equity / self.week_start - 1

    @property
    def fall(self) -> float:
        return self.equity / self.peak - 1

    @property
    def must_exit(self) -> str | None:
        """These limits close an open position as well as blocking new ones."""
        if self.shut:
            return "overall drawdown limit"
        return "weekly loss limit" if self.weekly_hit else None

    @property
    def entry_block(self) -> str | None:
        return self.must_exit or ("daily loss limit" if self.daily_hit else None)
