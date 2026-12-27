"""Get price data from the local cache, Yahoo Finance or a user's CSV file."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from config import FIRST_DAY, INDEX_SYMBOL, SYMBOL
from data import cache
from data.validator import DataError, Quality, clean


@dataclass
class Dataset:
    prices: pd.DataFrame
    quality: Quality
    source: str

    @property
    def last_day(self) -> pd.Timestamp:
        return self.prices.index[-1]


def download(symbol: str) -> pd.DataFrame:
    """Fetch daily candles from Yahoo Finance. Fails loudly instead of returning nothing."""
    import yfinance as yf  # slow to import, and only needed here

    try:
        frame = yf.download(symbol, start=FIRST_DAY, auto_adjust=False, progress=False,
                            multi_level_index=False)
    except Exception as error:
        raise DataError(f"Yahoo Finance could not be reached for {symbol}: {error}") from error
    if frame is None or frame.empty:
        raise DataError(f"Yahoo Finance returned nothing for {symbol}. Upload a CSV file instead.")
    frame = frame.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
    frame.index = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
    return frame


def refresh() -> None:
    """Replace the cached files. Both downloads must work before either file changes."""
    frames = {symbol: download(symbol) for symbol in (SYMBOL, INDEX_SYMBOL)}
    for symbol, frame in frames.items():
        cache.write(symbol, frame)


def load(correct_prints: bool = True) -> Dataset:
    """The bundled NIFTYBEES history, downloaded first if the cache is empty."""
    if cache.read(SYMBOL) is None or cache.read(INDEX_SYMBOL) is None:
        refresh()
    index = cache.read(INDEX_SYMBOL).dropna() if correct_prints else None
    prices, quality = clean(cache.read(SYMBOL), index)
    return Dataset(prices, quality, "Yahoo Finance (saved copy)")


def load_csv(file, name: str = "uploaded file") -> Dataset:
    """Read a user's CSV with date, open, high, low, close and volume columns."""
    try:
        frame = pd.read_csv(file)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as error:
        raise DataError(f"This does not look like a CSV file: {error}") from error
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    if "date" not in frame:
        raise DataError("The file needs a 'date' column.")
    frame.index = pd.DatetimeIndex(pd.to_datetime(frame.pop("date"), errors="coerce"), name="date")
    prices, quality = clean(frame)
    return Dataset(prices, quality, f"CSV: {name}")
