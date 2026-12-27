"""What a trade costs, and at what price an exit really fills."""
from __future__ import annotations

from typing import NamedTuple

from config import BUY, Costs


class Bar(NamedTuple):
    open: float
    high: float
    low: float
    close: float


def charges(side: str, value: float, costs: Costs) -> float:
    """Rupee charges on one order. Slippage is handled in the price instead."""
    brokerage = min(value * costs.brokerage, costs.brokerage_cap)
    exchange = value * costs.exchange
    fees = brokerage + exchange + costs.gst * (brokerage + exchange)
    if side == BUY:
        return fees + value * costs.stamp_buy
    return fees + value * costs.stt_sell + costs.depository_sell


def exit_fill(bar: Bar, stop: float, target: float) -> tuple[float, str] | None:
    """Price and reason if the stop or the target was reached today.

    A day's candle does not show which came first. If both were touched we assume
    the stop, the worse case. A gap past a level fills at the open.
    """
    if bar.open <= stop:
        return bar.open, "stop, after a gap"
    if bar.open >= target:
        return bar.open, "target"
    if bar.low <= stop:
        return stop, "stop"
    if bar.high >= target:
        return target, "target"
    return None
