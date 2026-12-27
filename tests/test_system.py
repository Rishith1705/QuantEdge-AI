"""Run with: python -m unittest"""
import unittest
from dataclasses import replace

import numpy as np
import pandas as pd

from fivefactor import data, seal
from fivefactor.backtest import run
from fivefactor.config import Config
from fivefactor.engine import BUY, OUT, SELL, decide
from fivefactor.factors import FACTORS, score_all
from fivefactor.risk import RiskDesk, lots_for

CFG = Config()
FREE = replace(CFG, cost_side=0.0, carry=0.0)


def flat_scores(value: float) -> dict[str, float]:
    return {name: value for name in FACTORS}


def market(closes, opens=None, spread=50.0):
    """A made-up market. The first 20 quiet days let ATR settle."""
    closes = np.array([10_000.0] * 20 + list(closes))
    opens = closes.copy() if opens is None else np.array([10_000.0] * 20 + list(opens))
    days = pd.bdate_range("2020-01-01", periods=len(closes))
    return pd.DataFrame({"open": opens, "high": np.maximum(opens, closes) + spread,
                         "low": np.minimum(opens, closes) - spread, "close": closes}, index=days)


def simulate(prices, score, cfg=FREE):
    scores = pd.DataFrame({n: score for n in FACTORS}, index=prices.index, dtype=float)
    return run(prices, scores, cfg, str(prices.index[19].date()), str(prices.index[-1].date()))


class DecisionTests(unittest.TestCase):
    def test_buy_sell_and_stay_out(self):
        self.assertEqual(decide(flat_scores(0.5), CFG).action, BUY)
        self.assertEqual(decide(flat_scores(-0.5), CFG).action, SELL)
        self.assertEqual(decide(flat_scores(0.05), CFG).action, OUT)

    def test_two_loud_factors_cannot_outvote_the_rest(self):
        call = decide(flat_scores(0.0) | {"trend": 1.0, "dip": 1.0}, CFG)
        self.assertGreater(call.conviction, CFG.buy_at)
        self.assertEqual(call.action, OUT)

    def test_missing_data_means_stay_out(self):
        self.assertEqual(decide(flat_scores(1.0) | {"rupee": float("nan")}, CFG).action, OUT)

    def test_pushes_add_up_to_conviction(self):
        call = decide({"trend": .9, "fear": .3, "rupee": -.2, "dip": .4, "curiosity": .1}, CFG)
        self.assertAlmostEqual(sum(call.scores.values()), call.conviction)


class RiskTests(unittest.TestCase):
    def test_a_stop_costs_no_more_than_planned(self):
        lots = lots_for(1e7, 20_000, 400, CFG)
        loss = lots * CFG.lot * (400 + 2 * CFG.cost_side * 20_000)
        self.assertGreater(lots, 0)
        self.assertLessEqual(loss, 1e7 * CFG.risk_per_trade)

    def test_leverage_is_capped(self):
        self.assertLessEqual(lots_for(1e7, 20_000, 1, CFG) * CFG.lot * 20_000, 1.5e7)

    def test_month_limit_resets_but_overall_limit_does_not(self):
        desk = RiskDesk(CFG, 100, 100)
        desk.new_day(pd.Timestamp("2020-01-02"), 100)
        desk.close_of_day(96)
        self.assertEqual(desk.must_exit, "monthly loss limit")
        desk.new_day(pd.Timestamp("2020-02-03"), 96)
        self.assertIsNone(desk.must_exit)
        desk.close_of_day(87)
        desk.new_day(pd.Timestamp("2020-03-02"), 87)
        self.assertEqual(desk.must_exit, "overall loss limit")

    def test_target_blocks_entries_but_not_open_trades(self):
        desk = RiskDesk(CFG, 100, 100)
        desk.close_of_day(101.5)
        self.assertEqual(desk.entry_block, "monthly target reached")
        self.assertIsNone(desk.must_exit)


class BacktestTests(unittest.TestCase):
    def test_enters_at_the_next_open(self):
        prices = market([10_010, 10_020, 10_030], opens=[10_005, 10_015, 10_025])
        trade = simulate(prices, 1.0).trades[0]
        self.assertEqual((trade.entry_day, trade.entry), (prices.index[19], 10_000.0))

    def test_gap_fills_at_the_open_not_the_stop(self):
        trade = simulate(market([10_000, 9_000], opens=[10_000, 9_100]), 1.0).trades[0]
        self.assertEqual((trade.exit_reason, trade.exit), ("stop", 9_100.0))
        self.assertLess(trade.exit, trade.stop)

    def test_short_profits_from_a_fall(self):
        result = simulate(market([9_950, 9_900, 9_850]), -1.0)
        self.assertEqual(result.trades[0].side, -1)
        self.assertGreater(result.equity.iloc[-1], CFG.capital)

    def test_trade_profits_add_up_to_equity(self):
        result = simulate(market([10_050, 10_100, 9_700, 9_900, 10_200]), 1.0, CFG)
        self.assertAlmostEqual(CFG.capital + sum(t.pnl for t in result.trades),
                               result.equity.iloc[-1], places=4)

    def test_costs_reduce_profit(self):
        prices = market([10_050, 10_100, 10_150])
        self.assertLess(simulate(prices, 1.0, CFG).equity.iloc[-1],
                        simulate(prices, 1.0).equity.iloc[-1])


class HonestyTests(unittest.TestCase):
    """The checks that matter most: nothing may see the future."""

    @classmethod
    def setUpClass(cls):
        prices, views, _ = data.load()
        cls.prices, cls.views = prices[:"2019-12-31"], views[:"2019-12-31"]

    def test_scores_do_not_change_when_the_future_is_removed(self):
        cut = "2018-06-29"
        early = score_all(self.prices[:cut], self.views[:cut])
        pd.testing.assert_frame_equal(early, score_all(self.prices, self.views)[:cut])

    def test_results_do_not_change_when_the_future_is_different(self):
        cut, window = "2018-06-29", ("2016-01-01", "2019-12-31")
        changed = self.prices.copy()
        changed.loc[changed.index > cut, ["open", "high", "low", "close"]] *= 0.5
        runs = [run(p, score_all(p, self.views), CFG, *window) for p in (self.prices, changed)]
        pd.testing.assert_series_equal(runs[0].equity[:cut], runs[1].equity[:cut])

    def test_late_data_is_not_used_early(self):
        days = pd.bdate_range("2020-01-06", periods=5)
        known = data.as_known(pd.Series(range(5), index=days, dtype=float), days, 2)
        self.assertTrue(known.iloc[:2].isna().all())
        self.assertEqual(known.iloc[2], 0.0)

    def test_scores_stay_in_range(self):
        scores = score_all(self.prices, self.views)
        self.assertLessEqual(scores.abs().max().max(), 1.0)

    def test_bad_price_rows_are_removed_and_counted(self):
        prices = market([10_000] * 3)
        prices.iloc[2, 1] = 1.0       # high below the close
        prices.iloc[4, 3] = np.nan
        kept, counts = data.clean_prices(prices)
        self.assertEqual((len(kept), counts["blank"], counts["impossible"]), (21, 1, 1))

    def test_fingerprint_is_stable(self):
        self.assertEqual(seal.fingerprint(), seal.fingerprint())


if __name__ == "__main__":
    unittest.main()
