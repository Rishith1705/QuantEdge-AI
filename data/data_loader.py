"""Get price data from the local cache, Yahoo Finance or a user's CSV file."""
from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

from config import FIRST_DAY, INDEX_SYMBOL, STORE, SYMBOL
from data import cache
from data.validator import DataError, Quality, clean

FILLER = set("a about any buy can company do for good how i in invest investing is it me now of on or performance "
             "price sell share shares should stock stocks tell the to trade trading what".split())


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
        raise DataError(f"Yahoo Finance returned nothing for {symbol}.")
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


def company_words(question: str) -> str:
    """Keep the company name from a typed question: "Is TCS good to buy?" becomes "TCS"."""
    words = re.findall(r"[\w&.\-]+", question)
    return " ".join(w.strip(".") for w in words if w.strip(".").lower() not in FILLER)


def company_list() -> dict[str, str]:
    """Every company on NSE's official list (saved copy), as {symbol: company name}."""
    frame = pd.read_csv(STORE / "nse_companies.csv", keep_default_na=False)
    return dict(zip(frame.symbol + ".NS", frame["name"]))


def search_list(question: str, companies: dict[str, str]) -> dict[str, str]:
    """Companies matching typed text in any case, best first: exact symbol, then beginnings, then anywhere."""
    text = (company_words(question) or question.strip()).lower()
    words = text.split()
    ranked = []
    for symbol, name in companies.items():
        code, title = symbol.removesuffix(".NS").lower(), name.lower()
        if words and all(w in code or w in title for w in words):
            starts = code.startswith(text) or title.startswith(text)
            word_starts = all(f" {title}".find(f" {w}") >= 0 for w in words)
            ranked.append((code != text, not starts, not word_starts, title, symbol))
    return {symbol: companies[symbol] for *_, symbol in sorted(ranked)}


def find_companies(question: str) -> dict[str, str]:
    """Online search for names missing from the saved list, as {symbol: company name}."""
    import yfinance as yf

    name = company_words(question)
    if not name:
        return {}
    try:
        quotes = yf.Search(name, max_results=20, news_count=0).quotes
    except Exception as error:
        raise DataError(f"The company search could not be reached: {error}") from error
    return {q["symbol"]: q.get("longname") or q.get("shortname") or q["symbol"] for q in quotes
            if q.get("symbol", "").endswith(".NS") and q.get("quoteType") == "EQUITY"}


def load_company(symbol: str, name: str) -> Dataset:
    """A company's daily prices. Never saved to disk, so the tested data stays as it is."""
    prices, quality = clean(download(symbol))
    return Dataset(prices, quality, f"Yahoo Finance: {name}")
