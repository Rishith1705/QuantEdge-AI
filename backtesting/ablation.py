"""Remove one factor at a time to see what each one is worth."""
from __future__ import annotations

from dataclasses import replace

import pandas as pd

from backtesting.backtest_engine import Window, run
from backtesting.metrics import summary
from config import FACTOR_NAMES, Settings
from engine.strategy import Signals, redecide


def without(settings: Settings, factor: str) -> Settings:
    """Weight set to zero. The engine rescales the other four to add up to 100%."""
    weights = {**settings.strategy.weights, factor: 0.0}
    return replace(settings, strategy=replace(settings.strategy, weights=weights))


def ablate(signals: Signals, settings: Settings, window: Window) -> pd.DataFrame:
    """`helped` is the full system's return minus the return without that factor."""
    def measure(case: Settings) -> dict[str, float]:
        return summary(run(redecide(signals, case.strategy), case, window), case.risk.capital)

    full = measure(settings)
    rows = {"All five factors": full} | {
        f"Without {label}": measure(without(settings, name)) for name, label in FACTOR_NAMES.items()}
    table = pd.DataFrame(rows).T
    table["helped"] = full["total_return"] - table.total_return
    return table
