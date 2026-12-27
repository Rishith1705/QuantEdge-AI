"""Download, clean and line up the data so no row knows the future."""
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

FOLDER = Path(__file__).resolve().parent.parent / "data"
MARKETS = {"nifty": "^NSEI", "vix": "^INDIAVIX", "usdinr": "INR=X"}
ARTICLES = ["Stock_market_crash", "Bear_market", "Financial_crisis", "Recession"]
FIRST_DAY, LAST_DAY = "2015-01-01", "2026-12-26"
MAX_STALE = pd.Timedelta(days=7)


def _get(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research script)"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.load(reply)


def _market(symbol: str) -> pd.DataFrame:
    start, end = (int(pd.Timestamp(d, tz="UTC").timestamp()) for d in (FIRST_DAY, LAST_DAY))
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}"
           f"?period1={start}&period2={end}&interval=1d")
    result = _get(url)["chart"]["result"][0]
    zone = timezone(timedelta(seconds=result["meta"]["gmtoffset"]))
    dates = [datetime.fromtimestamp(t, zone).date() for t in result["timestamp"]]
    quote = result["indicators"]["quote"][0]
    return pd.DataFrame({k: quote[k] for k in ("open", "high", "low", "close")},
                        index=pd.DatetimeIndex(dates, name="date")).round(4)


def _views(article: str) -> pd.Series:
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/"
           f"all-access/user/{article}/daily/20150701/{LAST_DAY.replace('-', '')}")
    items = _get(url)["items"]
    dates = pd.to_datetime([i["timestamp"][:8] for i in items])
    return pd.Series([i["views"] for i in items], index=dates, name=article)


def download() -> None:
    """Refresh the CSV files in data/. Not needed to reproduce the report."""
    FOLDER.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        markets = dict(zip(MARKETS, pool.map(_market, MARKETS.values())))
        views = pd.concat(pool.map(_views, ARTICLES), axis=1).rename_axis("date")
    for name, frame in markets.items():
        frame.to_csv(FOLDER / f"{name}.csv")
    views.to_csv(FOLDER / "wiki_views.csv")


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(FOLDER / f"{name}.csv", index_col="date", parse_dates=True)


def clean_prices(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Drop unusable NIFTY rows and count them. Prices are never invented."""
    blank = raw.isna().any(axis=1)
    repeated = raw.index.duplicated(keep="last")
    kept = raw[~blank & ~repeated].sort_index()
    impossible = ((kept.high < kept[["open", "close"]].max(axis=1) - 0.01)
                  | (kept.low > kept[["open", "close"]].min(axis=1) + 0.01) | (kept.low <= 0))
    counts = {"blank": int(blank.sum()), "repeated": int(repeated.sum()),
              "impossible": int(impossible.sum())}
    return kept[~impossible], counts


def as_known(series: pd.DataFrame | pd.Series, days: pd.DatetimeIndex, lag_days: int):
    """Value available at each trading day's close if publication takes `lag_days`."""
    published = series.dropna()
    published = published[~published.index.duplicated(keep="last")].sort_index()
    published.index = published.index + pd.Timedelta(days=lag_days)
    return published.reindex(days, method="ffill", tolerance=MAX_STALE)


def load() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Return (prices, wiki views, cleaning counts), one row per NIFTY trading day."""
    prices, counts = clean_prices(_read("nifty"))
    prices = prices.copy()
    prices["vix"] = as_known(_read("vix")["close"], prices.index, 0)
    # The currency day ends after the Indian close, so use the day before.
    prices["usdinr"] = as_known(_read("usdinr")["close"], prices.index, 1)
    # Wikipedia's daily counts appear the next day; two days is safe.
    # Weekly totals are taken on calendar days, before lining up with trading days.
    views = as_known(_read("wiki_views").rolling(7).mean(), prices.index, 2)
    return prices, views, counts
