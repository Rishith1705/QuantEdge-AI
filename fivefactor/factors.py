"""The five factors. Each returns a daily score from -1 (sell) to +1 (buy).

Every score on day t uses only data known at the close of day t.
"""
import numpy as np
import pandas as pd

YEAR = 252


def _rank(series: pd.Series) -> pd.Series:
    """Where today sits within the past year: lowest = -1, highest = +1."""
    return 2 * series.rolling(YEAR, min_periods=120).rank(pct=True) - 1


def trend(prices: pd.DataFrame, views: pd.DataFrame) -> pd.Series:
    """Six-month move, measured against normal volatility."""
    returns = np.log(prices.close).diff()
    return np.tanh(returns.rolling(120).sum() / (returns.rolling(120).std() * np.sqrt(120)))


def fear(prices: pd.DataFrame, views: pd.DataFrame) -> pd.Series:
    """Is fear already paid for? India VIX minus the volatility that really happened."""
    realised = np.log(prices.close).diff().rolling(20).std() * np.sqrt(YEAR) * 100
    return _rank(prices.vix - realised)


def rupee(prices: pd.DataFrame, views: pd.DataFrame) -> pd.Series:
    """A falling rupee often means foreign money is leaving."""
    return -_rank(prices.usdinr.pct_change(20, fill_method=None))


def dip(prices: pd.DataFrame, views: pd.DataFrame) -> pd.Series:
    """Buy short pullbacks, avoid chasing: the last week's move, reversed."""
    returns = np.log(prices.close).diff()
    return -np.tanh(returns.rolling(5).sum() / (returns.rolling(60).std() * np.sqrt(5)))


def curiosity(prices: pd.DataFrame, views: pd.DataFrame) -> pd.Series:
    """Our own factor: how unusually many people are reading about crashes.

    A rush of crash-reading on Wikipedia counts as a warning. We first guessed
    the opposite (panic means the selling is done); the design years disagreed.
    The median article is used so one page going viral cannot move the score.
    """
    unusual = np.log(views / views.rolling(120, min_periods=60).median())
    return -_rank(unusual.median(axis=1))


FACTORS = {f.__name__: f for f in (trend, fear, rupee, dip, curiosity)}


def score_all(prices: pd.DataFrame, views: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({name: f(prices, views) for name, f in FACTORS.items()})


def atr(prices: pd.DataFrame, days: int = 14) -> pd.Series:
    """Average true range: how far the price normally travels in a day."""
    before = prices.close.shift()
    true_range = pd.concat([prices.high - prices.low, (prices.high - before).abs(),
                            (prices.low - before).abs()], axis=1).max(axis=1, skipna=False)
    return true_range.rolling(days).mean()
