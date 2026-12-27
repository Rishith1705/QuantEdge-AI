"""Check and clean price data. Every change is counted and flagged, never silent."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

COLUMNS = ["open", "high", "low", "close", "volume"]
MIN_ROWS = 260            # a year of warm-up for the slowest indicators
OPEN_TOLERANCE = 0.01     # how far an ETF price may stray from what the index implies


class DataError(ValueError):
    """The data cannot be used. The message says what to fix."""


@dataclass
class Quality:
    rows_in: int = 0
    rows_out: int = 0
    counts: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def _fix_split_slips(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Undo days where the source applied a share split twice (price 10x too low)."""
    typical = frame.close.rolling(11, center=True, min_periods=3).median()
    factor = (typical / frame.close).round()
    slipped = (factor >= 2) & ((frame.close * factor / typical - 1).abs() < 0.05)
    factor = factor.where(slipped, 1.0)
    prices = frame[COLUMNS[:4]].mul(factor, axis=0)
    return prices.assign(volume=frame.volume / factor), slipped


def _fix_false_prints(frame: pd.DataFrame, index: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Replace ETF opens, highs and lows that the index says did not happen.

    The ETF holds the index's shares, so both should open with nearly the same gap.
    Thin opening trades in the ETF often do not. A price more than 1% away from the
    index-implied one is replaced by the implied one. Closing prices are never touched.
    """
    index = index.reindex(frame.index)
    implied = {
        "open": frame.close.shift() * index.open / index.close.shift(),
        "high": frame.close * index.high / index.close,
        "low": frame.close * index.low / index.close,
    }
    fixed, changed = frame.copy(), pd.Series(False, frame.index)
    for name, fair in implied.items():
        wrong = (frame[name] / fair - 1).abs() > OPEN_TOLERANCE
        fixed[name] = frame[name].where(~wrong, fair)
        changed |= wrong
    fixed["high"] = fixed[["open", "high", "close"]].max(axis=1)
    fixed["low"] = fixed[["open", "low", "close"]].min(axis=1)
    return fixed, changed


def clean(raw: pd.DataFrame, index: pd.DataFrame | None = None) -> tuple[pd.DataFrame, Quality]:
    """Return usable prices plus a record of everything removed or changed."""
    frame = raw.rename(columns=lambda c: str(c).strip().lower())
    missing = [c for c in COLUMNS if c not in frame]
    if missing:
        raise DataError(f"Missing columns: {', '.join(missing)}. Needed: date, {', '.join(COLUMNS)}.")
    frame = frame[COLUMNS].apply(pd.to_numeric, errors="coerce")
    quality = Quality(rows_in=len(frame))

    def drop(bad: pd.Series, label: str) -> None:
        nonlocal frame
        quality.counts[label] = int(bad.sum())
        frame = frame[~bad]

    drop(pd.Series(frame.index.isna(), frame.index), "Removed: unreadable date")
    frame = frame.sort_index(kind="stable")
    drop(pd.Series(frame.index.duplicated(keep="last"), frame.index), "Removed: repeated date")
    drop(frame.isna().any(axis=1), "Removed: blank value")
    drop(frame.volume <= 0, "Removed: no shares traded")
    top, bottom = frame[["open", "close"]].max(axis=1), frame[["open", "close"]].min(axis=1)
    drop((frame.low <= 0) | (frame.high < top * 0.9999) | (frame.low > bottom * 1.0001),
         "Removed: impossible prices")
    if index is not None:
        index = index[~index.index.duplicated(keep="last")].dropna(subset=COLUMNS[:4])
        # Mostly special weekend sessions: very thin, and nothing to check them against.
        drop(pd.Series(~frame.index.isin(index.index), frame.index), "Removed: no index price to check against")
    if len(frame) < MIN_ROWS:
        raise DataError(f"Only {len(frame)} usable days. At least {MIN_ROWS} are needed.")

    frame, slipped = _fix_split_slips(frame)
    quality.counts["Corrected: share split applied twice"] = int(slipped.sum())
    changed = pd.Series(False, frame.index)
    if index is not None:
        frame, changed = _fix_false_prints(frame, index)
        quality.counts["Corrected: price contradicted by the index"] = int(changed.sum())
    else:
        gaps = int(((frame.open / frame.close.shift() - 1).abs() > 0.04).sum())
        quality.notes.append(f"No index to check against. {gaps} days open more than 4% from the last close.")
    quality.rows_out = len(frame)
    return frame.assign(corrected=changed | slipped).rename_axis("date"), quality
