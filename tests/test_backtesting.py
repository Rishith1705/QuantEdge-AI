from dataclasses import replace
from types import SimpleNamespace

import pandas as pd
import pytest

from backtesting.backtest_engine import run
from backtesting.benchmark import buy_and_hold, ema_crossover
from backtesting.execution import Bar, charges, exit_fill
from backtesting.metrics import monthly_returns, summary
from backtesting.uncertainty import average_trade_range, verdict
from backtesting.walk_forward import fingerprint, split
from config import BUY, OUT, SELL, Costs, Settings
from engine.strategy import prepare
from tests.helpers import FREE_SETTINGS, random_market, scripted, window

FLAT = (100, 100.5, 99.5, 100)      # with a range of 1: stop 98, target 103


def play(bars, actions, settings=FREE_SETTINGS):
    signals = scripted(bars, actions)
    return run(signals, settings, window(signals))


@pytest.mark.parametrize("bar, expected", [
    (Bar(100, 101, 97, 99), (98, "stop")),
    (Bar(100, 104, 99, 103), (103, "target")),
    (Bar(100, 104, 97, 100), (98, "stop")),             # both touched: assume the worse
    (Bar(96, 99, 95, 98), (96, "stop, after a gap")),   # opened below the stop
    (Bar(105, 106, 104, 105), (105, "target")),
    (Bar(100, 101, 99, 100), None),
])
def test_exit_fill(bar, expected):
    assert exit_fill(bar, 98, 103) == expected


def test_a_signal_trades_at_the_next_open():
    result = play([FLAT, (101, 101.5, 100.5, 101), FLAT], [BUY, OUT, OUT])
    assert result.open_trade.entry == 101
    assert result.open_trade.entry_day == result.equity.index[0]


def test_target_and_stop_profit():
    won = play([FLAT, FLAT, (100, 104, 100, 103)], [BUY, OUT, OUT]).trades[0]
    lost = play([FLAT, FLAT, (100, 100, 97, 97)], [BUY, OUT, OUT]).trades[0]
    assert (won.quantity, won.pnl) == (2500, 7500)      # 5,000 / 2 per share
    assert lost.pnl == -5000                            # exactly 0.5% of equity


def test_sell_closes_a_position_and_never_opens_a_short():
    result = play([FLAT] * 4, [BUY, SELL, SELL, SELL])
    assert [t.exit_reason for t in result.trades] == ["SELL signal"]
    assert play([FLAT] * 4, [SELL] * 4).trades == []


def test_costs_by_hand():
    costs = Costs()
    fees = 20 + 100_000 * 0.0000307
    assert charges(BUY, 100_000, costs) == pytest.approx(fees * 1.18 + 15)
    assert charges(SELL, 100_000, costs) == pytest.approx(fees * 1.18 + 1 + 15.34)


def test_costs_reduce_profit_and_are_all_counted():
    bars, actions = [FLAT, FLAT, (100, 104, 100, 103)], [BUY, OUT, OUT]
    free, paid = play(bars, actions), play(bars, actions, Settings())
    trade = paid.trades[0]
    assert paid.equity.iloc[-1] < free.equity.iloc[-1]
    slippage = trade.quantity * (trade.entry - 100 + trade.target - trade.exit)
    assert paid.costs == pytest.approx(trade.fees + slippage)


def test_daily_loss_blocks_the_next_entry():
    settings = replace(FREE_SETTINGS, risk=replace(FREE_SETTINGS.risk, per_trade=0.02))
    result = play([FLAT, (100, 100, 97, 97), FLAT, FLAT], [BUY, BUY, BUY, OUT], settings)
    assert result.journal.did.tolist() == ["Enter and exit", "Blocked", "Enter"]
    assert result.journal.note.iloc[1] == "daily loss limit"


def test_trailing_stop_only_rises():
    settings = replace(FREE_SETTINGS, strategy=replace(FREE_SETTINGS.strategy, trail_atr=1.0))
    result = play([FLAT, FLAT, (100, 102, 100, 102), (102, 102, 100.5, 101)], [BUY] + [OUT] * 3, settings)
    assert result.trades[0].exit == 101         # highest close 102, less one range


def test_books_balance_on_a_long_run():
    prices = random_market(1500)
    settings = Settings()
    result = run(prepare(prices, settings.strategy), settings, (prices.index[0], prices.index[-1]))
    assert len(result.trades) > 10
    profit = sum(t.pnl for t in result.trades)
    if held := result.open_trade:
        profit += held.quantity * (prices.close.iloc[-1] - held.entry) - held.fees
    assert result.equity.iloc[-1] == pytest.approx(settings.risk.capital + profit)
    assert result.exposure.max() <= 1


def test_changing_the_future_does_not_change_the_past():
    prices, settings = random_market(1000), Settings()
    changed = prices.copy()
    changed.iloc[700:, :4] *= 1.3
    span = (prices.index[0], prices.index[-1])
    a, b = (run(prepare(p, settings.strategy), settings, span) for p in (prices, changed))
    cut = prices.index[699]
    pd.testing.assert_series_equal(a.equity[:cut], b.equity[:cut])


def test_buy_and_hold_tracks_the_price():
    prices = random_market()
    result = buy_and_hold(prices, FREE_SETTINGS, (prices.index[0], prices.index[-1]))
    growth = prices.close.iloc[-1] / prices.open.iloc[1]
    assert result.equity.iloc[-1] / 1_000_000 == pytest.approx(growth, rel=1e-3)


def test_ema_crossover_trades_and_stays_solvent():
    prices = random_market()
    result = ema_crossover(prices, Settings(), (prices.index[0], prices.index[-1]))
    assert result.trades and result.cash >= 0


def test_monthly_returns_multiply_to_the_total():
    prices = random_market()
    result = buy_and_hold(prices, Settings(), (prices.index[0], prices.index[-1]))
    months = monthly_returns(result.equity, 1_000_000)
    assert (1 + months).prod() - 1 == pytest.approx(summary(result, 1_000_000)["total_return"])


def test_splits_are_in_order_and_do_not_overlap():
    parts = list(split(random_market(1000).index).values())
    assert parts[0][1] < parts[1][0] and parts[1][1] < parts[2][0]


def test_fingerprint_notices_changes():
    prices, settings = random_market(), Settings()
    other = replace(settings, strategy=replace(settings.strategy, buy_at=30))
    assert fingerprint(settings, prices) != fingerprint(other, prices)


def fake_trades(*returns: float) -> SimpleNamespace:
    return SimpleNamespace(trades=[SimpleNamespace(pnl=r * 1000, equity_before=1000) for r in returns])


def test_luck_range_contains_the_average_and_repeats_exactly():
    mixed = fake_trades(*[0.01, -0.01] * 10)
    luck = average_trade_range(mixed)
    assert luck["low"] < luck["average"] < luck["high"] and luck == average_trade_range(mixed)
    assert verdict(luck) == "Could be luck"


@pytest.mark.parametrize("returns, reading", [
    ([0.01, 0.02] * 10, "Probably better than zero"), ([-0.01, -0.02] * 10, "Probably worse than zero"),
    ([0.01] * 4, "Too few trades to measure"), ([], "Too few trades to measure")])
def test_luck_reading(returns, reading):
    assert verdict(average_trade_range(fake_trades(*returns))) == reading
