"""Why the system decided what it did, on any day."""
from __future__ import annotations

import streamlit as st

from backtesting.backtest_engine import rejected
from config import BUY
from dashboard.common import HINTS, Context, call_card, chart, contribution_chart, percent
from engine.signal_explainer import explain
from engine.strategy import make_plan


def render(ctx: Context) -> None:
    st.title("Trading signals")
    st.write("Pick a day to see what the system decided at the close, and why.")
    days = ctx.data.prices.index
    start, end = ctx.window
    buys = [d for d, r in ctx.result.journal.iterrows() if r.did.startswith("Enter")]
    # A trade happens the day after its signal, so step back one trading day.
    default = days[days.get_loc(buys[-1]) - 1] if buys else end
    picked = st.date_input("Decision day", value=max(default, start), min_value=start, max_value=end)
    row = days.searchsorted(str(picked), side="right") - 1
    day, call = days[row], ctx.signals.decisions[row]
    if day.date() != picked:
        st.caption(f"The market was closed on that day. Showing {day:%d %b %Y}.")

    left, right = st.columns(2)
    with left:
        call_card(call.action, f"Close of {day:%d %b %Y}", f"Score {call.score:+.1f}. Confidence {call.confidence:.0f}%.")
        st.subheader("Why did the system make this decision?")
        st.write(explain(call))
    with right:
        st.subheader("What each factor added")
        if call.contributions:
            chart(contribution_chart(call.contributions), "signal_parts")
        else:
            st.info("The slowest indicators need about 200 trading days of history first.")

    st.subheader("Trade plan")
    if call.action == BUY:
        nxt = row + 1
        known = nxt < len(days)
        price = ctx.data.prices.open.iloc[nxt] if known else ctx.data.prices.close.iloc[row]
        equity = ctx.result.equity.loc[:day].iloc[-1] if day >= ctx.result.equity.index[0] else ctx.capital
        plan = make_plan(price * (1 + ctx.settings.costs.slippage), ctx.signals.atr.iloc[row], equity, equity, ctx.settings)
        cells = st.columns(4)
        cells[0].metric("Entry", f"₹{plan.entry:,.2f}")
        cells[1].metric("Stop-loss", f"₹{plan.stop:,.2f}", percent(plan.stop / plan.entry - 1), delta_color="off", delta_arrow="off", help=HINTS["stop"])
        cells[2].metric("Take-profit", f"₹{plan.target:,.2f}", percent(plan.target / plan.entry - 1), delta_color="off", delta_arrow="off", help=HINTS["target"])
        cells[3].metric("Reward for risk", f"{plan.reward_ratio:.1f} to 1", help=HINTS["ratio"])
        cells = st.columns(4)
        cells[0].metric("Shares", f"{plan.quantity:,}")
        cells[1].metric("Position value", f"₹{plan.quantity * plan.entry:,.0f}")
        cells[2].metric("Loss if stopped", f"₹{plan.max_loss:,.0f}", percent(-plan.max_loss / equity, 2), delta_color="off", delta_arrow="off")
        cells[3].metric("Size limited by", plan.limited_by.capitalize())
        basis = f"the next open, {days[nxt]:%d %b %Y}" if known else "the last close, because the next open is not known yet"
        st.caption(f"Entry uses {basis}, plus slippage. This is the plan for a fresh position. "
                   "An overnight gap can lose more than the stop allows.")
        if day in ctx.result.equity.index and known and days[nxt] in ctx.result.journal.index:
            actual = ctx.result.journal.loc[days[nxt]]
            st.write(f"In the backtest, the next day's action was: **{actual.did}**{f' ({actual.note})' if actual.note else ''}.")
    else:
        st.info("No entry plan, because the decision was not BUY.")

    st.subheader("Why were other trades rejected?")
    table = rejected(ctx.signals, ctx.result)
    if table.empty:
        st.info("No trade was refused in this period.")
        return
    reasons = st.multiselect("Reason", sorted(table["Why it was refused"].unique()), placeholder="All reasons")
    shown = table[table["Why it was refused"].isin(reasons)] if reasons else table
    st.dataframe(shown.sort_index(ascending=False), width="stretch", height=300, column_config={
        "Date": st.column_config.DateColumn(format="DD MMM YYYY"), "Score": st.column_config.NumberColumn(format="%+.0f")})
    st.caption("Days when the score crossed a threshold but no trade followed.")
