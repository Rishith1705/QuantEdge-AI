"""Did each factor help, and could the result be luck?"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import cache

import numpy as np
import pandas as pd

from .backtest import decide_all, run, simulate, without
from .config import Config
from .factors import FACTORS
from .metrics import summary

WORKERS = 4
FIRST_WEIGHTS = {"trend": 0.30, "fear": 0.20, "rupee": 0.15, "dip": 0.15, "curiosity": 0.20}


@cache
def _pool() -> ProcessPoolExecutor:
    """One set of workers for the whole run; starting them is the slow part."""
    return ProcessPoolExecutor(WORKERS)


def _measure(job) -> dict:
    prices, scores, cfg, window = job
    return summary(run(prices, scores, cfg, *window), cfg)


def _measure_all(jobs: list) -> list[dict]:
    return list(_pool().map(_measure, jobs))


def factor_checks(prices, scores, cfg: Config, window) -> pd.DataFrame:
    """Each factor removed from the team, and each factor trading alone."""
    names = list(FACTORS)
    solo = [replace(cfg, weights={n: float(n == name) for n in names}) for name in names]
    configs = [cfg] + [without(cfg, n) for n in names] + solo
    results = _measure_all([(prices, scores, c, window) for c in configs])
    full, removed, alone = results[0], results[1:6], results[6:]
    return pd.DataFrame({
        "helped": [full["total"] - r["total"] for r in removed],
        "without": [r["total"] for r in removed],
        "alone": [r["total"] for r in alone]}, index=names)


def stress(prices, scores, cfg: Config, window) -> pd.DataFrame:
    """Same rules under harsher costs and slightly different settings."""
    cases = {
        "As designed": cfg,
        "No costs (unrealistic)": replace(cfg, cost_side=0.0, carry=0.0),
        "Double trading costs": replace(cfg, cost_side=2 * cfg.cost_side),
        "Triple trading costs": replace(cfg, cost_side=3 * cfg.cost_side),
        "Easier to buy (0.15)": replace(cfg, buy_at=0.15),
        "Harder to buy (0.25)": replace(cfg, buy_at=0.25),
        "Tighter stop (1.5 ATR)": replace(cfg, stop_atr=1.5),
        "Wider stop (2.5 ATR)": replace(cfg, stop_atr=2.5),
        "Long only": replace(cfg, sell_at=-9.0),
        "No monthly target": replace(cfg, month_target=9.0),
    }
    return pd.DataFrame(_measure_all([(prices, scores, c, window) for c in cases.values()]),
                        index=list(cases))


def _slide(job) -> list[float]:
    """Total return for each shift. Decisions are made once, then moved."""
    prices, scores, cfg, window, block, shifts = job
    calls = decide_all(scores, cfg)
    first, last = block
    totals = []
    for shift in shifts:
        inside = calls[first:last]
        moved = calls[:first] + inside[-shift:] + inside[:-shift] + calls[last:]
        totals.append(simulate(prices, moved, cfg, *window).equity.iloc[-1] / cfg.capital - 1)
    return totals


def luck(prices, scores, cfg: Config, window, tries: int = 500, seed: int = 7) -> np.ndarray:
    """Total return when the same signals are slid to the wrong dates.

    Sliding keeps the signals' rhythm and their bias to buy, and breaks only the
    link to what the market did next. A real edge should beat most of these.
    """
    days = np.flatnonzero((prices.index >= window[0]) & (prices.index <= window[1]))
    block = (int(max(days[0] - 1, 0)), int(days[-1]) + 1)
    shifts = np.random.default_rng(seed).integers(40, block[1] - block[0] - 40, tries).tolist()
    jobs = [(prices, scores, cfg, window, block, shifts[w::WORKERS]) for w in range(WORKERS)]
    return np.concatenate(list(_pool().map(_slide, jobs)))


def revisions(prices, scores, cfg: Config, window) -> pd.DataFrame:
    """Every version we tried on the design years, in order."""
    first = scores.assign(curiosity=-scores.curiosity)
    old = replace(cfg, weights=FIRST_WEIGHTS)
    wide = replace(old, stop_atr=3.0, trail_atr=4.0)
    cases = {"v1: first idea": (first, old), "v1 with wider stops": (first, wide),
             "v2: curiosity reversed": (scores, old), "v3: v2 with wider stops": (scores, wide),
             "v4: v2 with equal weights (chosen)": (scores, cfg)}
    return pd.DataFrame(_measure_all([(prices, s, c, window) for s, c in cases.values()]),
                        index=list(cases))
