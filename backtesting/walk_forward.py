"""Time-ordered splits, the frozen final test, and stability checks."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace
from datetime import datetime, timezone

import pandas as pd

from backtesting.backtest_engine import Window, run
from backtesting.metrics import summary
from config import ARTIFACTS, ROOT, Settings
from engine.strategy import Signals, redecide

LOCK = ARTIFACTS / "final_test_lock.json"
OPENINGS = ARTIFACTS / "final_test_openings.jsonl"
LOGIC = ("factors/*.py", "engine/*.py", "risk/*.py", "backtesting/backtest_engine.py",
         "backtesting/execution.py", "data/validator.py")


def split(index: pd.DatetimeIndex) -> dict[str, Window]:
    """60% training, 20% validation, 20% final test, in date order."""
    a, b = int(len(index) * 0.6), int(len(index) * 0.8)
    return {"Training": (index[0], index[a - 1]), "Validation": (index[a], index[b - 1]),
            "Final test": (index[b], index[-1])}


def fingerprint(settings: Settings, prices: pd.DataFrame) -> str:
    """One hash over the settings, the trading code and the cleaned prices."""
    digest = hashlib.sha256(json.dumps(asdict(settings), sort_keys=True).encode())
    for path in sorted(p for pattern in LOGIC for p in ROOT.glob(pattern)):
        digest.update(path.name.encode() + path.read_bytes().replace(b"\r\n", b"\n"))
    digest.update(prices.round(4).to_csv(lineterminator="\n").encode())
    return digest.hexdigest()


def lock(settings: Settings, prices: pd.DataFrame) -> dict:
    """Freeze the settings and data before the final test is opened."""
    record = {"locked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "fingerprint": fingerprint(settings, prices)}
    ARTIFACTS.mkdir(exist_ok=True)
    LOCK.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    return record


def is_locked(settings: Settings, prices: pd.DataFrame) -> bool:
    if not LOCK.exists():
        return False
    return json.loads(LOCK.read_text(encoding="utf-8"))["fingerprint"] == fingerprint(settings, prices)


def log_opening(settings: Settings, prices: pd.DataFrame, total_return: float) -> int:
    """Record a look at the final test. Returns how many different versions have seen it."""
    entry = {"opened_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "fingerprint": fingerprint(settings, prices), "total_return": round(total_return, 6)}
    with OPENINGS.open("a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")
    return versions_seen()


def versions_seen() -> int:
    if not OPENINGS.exists():
        return 0
    lines = OPENINGS.read_text(encoding="utf-8").splitlines()
    return len({json.loads(line)["fingerprint"] for line in lines})


def by_year(signals: Signals, settings: Settings, window: Window) -> pd.DataFrame:
    """The same fixed rules, restarted with fresh capital in each calendar year."""
    rows = {}
    for year in range(window[0].year, window[1].year + 1):
        part = (max(window[0], pd.Timestamp(year, 1, 1)), min(window[1], pd.Timestamp(year, 12, 31)))
        rows[str(year)] = summary(run(signals, settings, part), settings.risk.capital)
    return pd.DataFrame(rows).T


def sensitivity(signals: Signals, settings: Settings, window: Window) -> pd.DataFrame:
    """One change at a time. For judging fragility on validation data, not for choosing settings."""
    s, costs = settings.strategy, settings.costs
    cases = {
        "As designed": settings,
        "Thresholds at 25": replace(settings, strategy=replace(s, buy_at=25, sell_at=-25)),
        "Thresholds at 30": replace(settings, strategy=replace(s, buy_at=30, sell_at=-30)),
        "Thresholds at 40": replace(settings, strategy=replace(s, buy_at=40, sell_at=-40)),
        "Thresholds at 45": replace(settings, strategy=replace(s, buy_at=45, sell_at=-45)),
        "Stop at 1.5 ATR": replace(settings, strategy=replace(s, stop_atr=1.5)),
        "Stop at 2.5 ATR": replace(settings, strategy=replace(s, stop_atr=2.5)),
        "Target at 2 ATR": replace(settings, strategy=replace(s, target_atr=2.0)),
        "Target at 4 ATR": replace(settings, strategy=replace(s, target_atr=4.0)),
        "Trailing stop at 2.5 ATR": replace(settings, strategy=replace(s, trail_atr=2.5)),
        "Double slippage": replace(settings, costs=replace(costs, slippage=2 * costs.slippage)),
        "Triple slippage": replace(settings, costs=replace(costs, slippage=3 * costs.slippage)),
    }
    return pd.DataFrame({name: summary(run(redecide(signals, c.strategy), c, window), c.risk.capital)
                         for name, c in cases.items()}).T
