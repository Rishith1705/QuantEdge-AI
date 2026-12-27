import numpy as np
import pandas as pd
import pytest

from factors import FACTORS, score_all
from factors.common import rsi
from factors.overnight_shock import details
from factors.volatility import rank
from tests.helpers import random_market


def candles(rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"],
                        index=pd.bdate_range("2024-01-01", periods=len(rows))).assign(volume=1.0)


@pytest.mark.parametrize("name", FACTORS)
def test_scores_stay_between_minus_100_and_100(name):
    score = FACTORS[name].score(random_market())
    assert score.abs().max() <= 100 + 1e-9
    assert score.notna().sum() > 400


@pytest.mark.parametrize("cut", [300, 450, 600])
def test_no_factor_sees_the_future(cut):
    prices = random_market()
    pd.testing.assert_frame_equal(score_all(prices[:cut]), score_all(prices)[:cut])
    pd.testing.assert_series_equal(rank(prices[:cut]), rank(prices)[:cut])


def steady(rate):
    close = 100 * (1 + rate) ** np.arange(400) * (1 + 0.001 * np.sin(np.arange(400)))
    return candles(np.c_[close, close * 1.002, close * 0.998, close])


def test_trend_and_momentum_follow_direction():
    for name in ("trend", "momentum"):
        assert FACTORS[name].score(steady(0.003)).iloc[-1] > 50
        assert FACTORS[name].score(steady(-0.003)).iloc[-1] < -50


def test_rsi_limits():
    assert rsi(pd.Series(np.arange(1.0, 40))).iloc[-1] == 100
    assert rsi(pd.Series(np.ones(40))).iloc[-1] == 50


def test_wild_markets_score_badly_for_volatility():
    prices = random_market()
    prices.iloc[-20:, 1] *= 1.05
    prices.iloc[-20:, 2] *= 0.95
    prices.iloc[-20::2, 3] *= 1.04
    assert FACTORS["volatility"].score(prices).iloc[-1] < -50


def test_volume_on_rising_days_is_bullish():
    prices = random_market()
    rising = prices.close.diff() > 0
    prices["volume"] = np.where(rising, 9000.0, 1000.0)
    assert FACTORS["volume"].score(prices).iloc[50:].mean() > 30


def test_osa_events():
    quiet = [(100, 101, 99, 100)] * 20
    def last(row):
        return details(candles(quiet + [row])).iloc[-1]
    repaired, continued = last((97, 100, 97, 100)), last((97, 97, 94, 94))
    faded, extended = last((103, 103, 100, 100)), last((103, 106, 103, 106))
    assert repaired.event == pytest.approx(1.0)     # 0.6 x 1 + 0.4 x 1
    assert continued.event == pytest.approx(-1.0)
    assert faded.event == pytest.approx(-1.0)
    assert extended.event == pytest.approx(0.7)     # a rise that extends earns half response credit


def test_osa_is_zero_without_gaps():
    assert FACTORS["osa"].score(candles([(100, 101, 99, 100)] * 40)).iloc[-1] == 0
