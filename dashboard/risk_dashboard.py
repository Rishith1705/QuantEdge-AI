"""Limits, and how much of each has been used."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.common import BAD, BLUE, WARN, Context, chart, drawdown_chart, percent
from risk.drawdown import drawdown


def _budget(label: str, used: float, limit: float) -> None:
    share = max(0.0, used) / limit
    if label == "Risk per trade":       # sizing aims to use all of this one, so full is normal
        colour, word = BLUE, "Planned loss if the open trade is stopped" if used else "No open trade"
    else:
        colour, word = ((BAD, "Limit reached") if share >= 1 else (WARN, "Close to the limit") if share >= 0.75
                        else (BLUE, "Within limit"))
    st.html(f'<div><b>{label}</b><div class="bar"><i style="width:{min(share, 1):.0%};background:{colour}"></i></div>'
            f'{used:.2%} of {limit:.1%}. {word}.</div>')


def render(ctx: Context) -> None:
    st.title("Risk management")
    desk, limits, trade, result = ctx.result.risk, ctx.settings.risk, ctx.result.open_trade, ctx.result
    st.caption(f"Account at the close of {result.equity.index[-1]:%d %b %Y}, the end of the selected period.")
    if desk.must_exit:
        st.error(f"Trading stopped: {desk.must_exit}.", icon=":material/block:")
    elif desk.entry_block:
        st.warning(f"No new trades next session: {desk.entry_block}.", icon=":material/warning:")
    else:
        st.success("All limits are clear. New trades are allowed.", icon=":material/check_circle:")

    st.subheader("Risk budget used")
    at_risk = max(0.0, trade.quantity * (trade.entry - trade.stop)) / trade.equity_before if trade else 0.0
    cells = st.columns(4)
    for cell, args in zip(cells, [("Risk per trade", at_risk, limits.per_trade), ("Daily loss", -desk.day_change, limits.daily_loss),
                                  ("Weekly loss", -desk.week_change, limits.weekly_loss), ("Overall drawdown", -desk.fall, limits.max_drawdown)]):
        with cell:
            _budget(args[0], max(0.0, args[1]), args[2])

    st.subheader("Open position")
    if trade:
        cells = st.columns(4)
        cells[0].metric("Current exposure", f"{result.exposure.iloc[-1]:.0%}")
        cells[1].metric("Entry", f"₹{trade.entry:,.2f}")
        cells[2].metric("Stop-loss", f"₹{trade.stop:,.2f}")
        cells[3].metric("Take-profit", f"₹{trade.target:,.2f}")
    else:
        st.info("No position is open, so exposure is 0%.")

    st.subheader("Drawdown against the shutdown limit")
    chart(drawdown_chart(drawdown(result.equity, ctx.capital), limits.max_drawdown), "risk_drawdown")

    stats = ctx.stats()
    st.subheader("Did the limits hold?")
    st.dataframe(pd.DataFrame({
        "Limit or target": [f"{limits.per_trade:.1%} of equity", f"{limits.daily_loss:.0%}", f"{limits.weekly_loss:.0%}",
                            f"{limits.max_drawdown:.0%}", f"{limits.month_target:.0%} a month"],
        "Worst or actual": [percent(stats["worst_trade"], 2), percent(stats["worst_day"], 2),
                            percent(result.equity.resample("W").last().pct_change().min(), 2),
                            percent(stats["max_drawdown"], 2),
                            f"reached in {stats['months_on_target']} of {stats['months']} months"],
    }, index=["Loss per trade", "Loss per day", "Loss per week", "Overall drawdown", "Profit target"]), width="stretch")
    st.caption("The profit target and the risk limits pull against each other. A winning trade earns about 0.75% of equity "
               "and trades take weeks, so 2% in a month is almost out of reach at this risk. We kept both and report the miss. "
               "Losses per trade include charges, so they can pass 0.5% slightly.")
    if desk.breaches:
        st.subheader("Limits reached")
        st.dataframe(pd.DataFrame([(d.date(), k, percent(v, 2)) for d, k, v in desk.breaches],
                                  columns=["Date", "Limit", "Loss"]), hide_index=True, width="stretch")
