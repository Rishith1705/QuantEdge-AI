"""Raw downloads kept as CSV files, exactly as received."""
from __future__ import annotations

import pandas as pd

from config import STORE


def _path(symbol: str):
    return STORE / f"{symbol.replace('^', '')}.csv"


def read(symbol: str) -> pd.DataFrame | None:
    path = _path(symbol)
    return pd.read_csv(path, index_col="date", parse_dates=True) if path.exists() else None


def write(symbol: str, frame: pd.DataFrame) -> None:
    STORE.mkdir(parents=True, exist_ok=True)
    frame.round(4).to_csv(_path(symbol), index_label="date")
