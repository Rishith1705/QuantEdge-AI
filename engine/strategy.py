"""From prices to daily decisions, and from a decision to a trade plan."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from config import Settings, Strategy
from engine.decision_engine import Decision, decide_all
from engine.position_sizing import position_size
from factors import score_all
from factors.common import atr
from factors.volatility import rank


@dataclass
class Signals:
    prices: pd.DataFrame
    scores: pd.DataFrame
    vol_rank: pd.Series
    atr: pd.Series
    decisions: list[Decision]


def prepare(prices: pd.DataFrame, rules: Strategy) -> Signals:
    scores, vol_rank = score_all(prices), rank(prices)
    return Signals(prices, scores, vol_rank, atr(prices), decide_all(scores, vol_rank, rules))


def redecide(signals: Signals, rules: Strategy) -> Signals:
    """Same factor scores, different rules. Skips recalculating the factors."""
    return Signals(signals.prices, signals.scores, signals.vol_rank, signals.atr,
                   decide_all(signals.scores, signals.vol_rank, rules))


@dataclass(frozen=True)
class Plan:
    entry: float
    stop: float
    target: float
    quantity: int
    limited_by: str
    max_loss: float         # if the stop fills at its price, before charges
    reward_ratio: float


def make_plan(entry: float, day_range: float, equity: float, cash: float, settings: Settings) -> Plan:
    rules = settings.strategy
    stop, target = entry - rules.stop_atr * day_range, entry + rules.target_atr * day_range
    size = position_size(equity, cash, entry, stop, settings)
    return Plan(entry, stop, target, size.quantity, size.limited_by, size.quantity * (entry - stop),
                rules.target_atr / rules.stop_atr)
