import pandas as pd
import pytest

from config import Risk, Settings
from engine.position_sizing import position_size
from risk.drawdown import drawdown
from risk.risk_manager import RiskManager
from tests.helpers import FREE_SETTINGS

MONDAY = pd.Timestamp("2024-01-01")


def test_size_follows_the_formula():
    size = position_size(1_000_000, 1_000_000, 200, 192, FREE_SETTINGS)
    assert (size.quantity, size.limited_by) == (625, "risk per trade")     # 5,000 / 8


def test_exposure_and_cash_caps():
    assert position_size(1_000_000, 1_000_000, 200, 199.9, FREE_SETTINGS).quantity == 5000
    capped = position_size(1_000_000, 10_000, 200, 199, FREE_SETTINGS)
    assert (capped.quantity, capped.limited_by) == (50, "available cash")


def test_a_full_cash_order_can_pay_its_charges():
    from backtesting.execution import charges
    settings = Settings()
    size = position_size(1_000_000, 10_000, 200, 199, settings)
    assert size.quantity * 200 + charges("BUY", size.quantity * 200, settings.costs) <= 10_000


def test_no_size_without_a_valid_stop():
    assert position_size(1_000_000, 1_000_000, 200, 200, FREE_SETTINGS).quantity == 0


def test_drawdown():
    equity = pd.Series([110.0, 99.0, 121.0])
    assert drawdown(equity, 100).tolist() == pytest.approx([0, -0.1, 0])
    assert drawdown(pd.Series([90.0]), 100).iloc[0] == pytest.approx(-0.1)


def walk(*equity, start=100.0):
    desk = RiskManager(Risk(), start)
    for day, value in zip(pd.bdate_range(MONDAY, periods=len(equity)), equity):
        desk.start_day(day)
        desk.end_day(day, value)
    return desk


def test_daily_limit_blocks_entries_for_one_day_only():
    assert walk(98.9).entry_block == "daily loss limit"
    assert walk(98.9).must_exit is None
    assert walk(98.9, 99.0).entry_block is None


def test_weekly_limit_exits_and_clears_next_week():
    desk = walk(99.1, 98.2, 97.3, 96.9)
    assert desk.must_exit == "weekly loss limit"
    desk.start_day(MONDAY + pd.Timedelta(days=7))
    assert desk.must_exit is None


def test_overall_limit_is_permanent():
    desk = walk(89.0)
    desk.start_day(MONDAY + pd.Timedelta(days=30))
    desk.end_day(MONDAY + pd.Timedelta(days=30), 120.0)
    assert desk.must_exit == "overall drawdown limit"
